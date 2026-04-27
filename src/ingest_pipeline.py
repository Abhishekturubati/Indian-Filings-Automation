import os
import asyncio
import hashlib
import json
import logging
import re
import sys
from enum import Enum
from typing import List, Tuple, Optional

from chonkie import MarkdownChef, Chunk, TableChunker, SemanticChunker
from llm import ChonkieOpenRouterEmbeddings
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama
from pydantic import Field, BaseModel

from chroma_store import indian_collection
from prompts import INDIA_TABLE_META_PROMPT_STR, INDIA_TABLE_SUMMARY_PROMPT_STR, \
    INDIA_TABLE_SUMMARY_PROMPT_SYS

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    handlers=[logging.StreamHandler(sys.stdout)]
)


class ActualClassified(str, Enum):
    CONSOLIDATED_BALANCE_SHEET = "CONSOLIDATED_BALANCE_SHEET"
    CONSOLIDATED_CASHFLOW = "CONSOLIDATED_CASHFLOW"
    CONSOLIDATED_INCOME_STMT = "CONSOLIDATED_INCOME_STMT"
    STANDALONE_BALANCE_SHEET = "STANDALONE_BALANCE_SHEET"
    STANDALONE_CASHFLOW = "STANDALONE_CASHFLOW"
    STANDALONE_INCOME_STMT = "STANDALONE_INCOME_STMT"
    OTHERS = "OTHERS"


class TableMetadata(BaseModel):
    table_title: str = Field(
        default="",
        description=(
            "The precise title (e.g., 'Consolidated Balance Sheet'). "
            "If not immediately above the table rows, scan the 'BEFORE TEXT' "
            "to find the most recent applicable table title."
        )
    )
    period: str = Field(
        default="",
        description="Financial period (e.g., 'Dec 31, 2024'). "
                    "If the header is missing in the current chunk, extract it from the "
                    "'BEFORE TEXT' where the table started."
    )
    currency_scale: str = Field(
        default="",
        alias="currency",  # handles LLM returning 'currency'
        description="The currency  (e.g., 'INR in Crores', 'USD Millions') and scale. "
                    "Look for 'Unit: INR' in the 'BEFORE TEXT' if not present locally."
    )
    footnotes: str = Field(
        default="",
        description="Footnotes provided immediately below the table. "
                    "If the table continues into the 'AFTER TEXT', leave this empty unless the footnotes appear in the current chunk."
    )
    actual_classified: ActualClassified = Field(
        default=ActualClassified.OTHERS,
        alias="classification",  # handles LLM returning 'classification'
        description="Classification of the table. If this is a continuation chunk, classify it based on the parent table found in 'BEFORE TEXT'."
    )
    headers: List[str] = Field(
        default_factory=list,
        description="A list of flattened column names. "
                    "If headers span multiple rows, merge them (e.g., 'COL[index] - Closing Balance - Book Value'). "
                    "Translate Chinese headers to English."
    )


class TableSummary(BaseModel):
    summary: str = Field(description="summary of table representation")


TABLE_META_PROMPT = ChatPromptTemplate.from_messages([
    ("user", INDIA_TABLE_META_PROMPT_STR),
])

TABLE_SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", INDIA_TABLE_SUMMARY_PROMPT_SYS),
    ("user", INDIA_TABLE_SUMMARY_PROMPT_STR),
])


async def get_llm():
    llm = ChatOllama(
        model="gpt-oss:120b-cloud",
        base_url="https://api.ollama.com",
        temperature=0,
        num_ctx=32768,  # increase if needed
    )
    return llm


async def heading_stack(markdown: str, upto_index: int, max_depth: int = 4) -> str:
    """Return a compact 'A > B > C' section path based on markdown headings before an index."""
    HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
    stack: List[Tuple[int, str]] = []
    for m in HEADING_RE.finditer(markdown[:upto_index]):
        level = len(m.group(1))
        title = m.group(2).strip()
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
    return " > ".join([t for _, t in stack][-max_depth:]) or "UNKNOWN_SECTION"


async def get_neighbor_text(text_chunks, table_chunks, start_index, end_index, k=100, before_limit=1400,
                            after_limit=800):
    """
    Generates context by interleaving text and existing tables.
    Example Output:
      Financial Statements...
      <<TABLE EXISTS>>
      The following assets...
    """

    # 1. Create a unified timeline of ALL elements
    # We tag them to know how to render them later
    timeline = []

    # Add all text chunks with permanent IDs based on original sort order
    sorted_text = sorted(text_chunks, key=lambda c: c.start_index)
    for idx, chunk in enumerate(sorted_text):
        if chunk.text.strip():  # Filter empty
            timeline.append({
                "type": "TEXT",
                "id": idx,  # Stable ID based on document order
                "start": chunk.start_index,
                "end": chunk.end_index,
                "content": chunk.text
            })

    # Add all table chunks
    for chunk in table_chunks:
        # Split the markdown content into lines
        lines = chunk.content.strip().split('\n')
        preview_lines = lines[:4]

        # Join them and add the continuity marker
        table_preview = "\n".join(preview_lines) + "\n<<TABLE_continuous>>\n"

        timeline.append({
            "type": "TABLE",
            "start": chunk.start_index,
            "end": chunk.end_index,
            "content": table_preview
        })

    # 2. Sort the timeline by start position
    timeline.sort(key=lambda x: x["start"])

    # 3. Split into Before and After relative to our current target
    # current target is defined by start_index / end_index
    before_items = [x for x in timeline if x["end"] <= start_index]
    after_items = [x for x in timeline if x["start"] >= end_index]

    # Take the last k items from the 'before' list
    target_prev = before_items[-k:]
    before_str = "".join([item["content"] for item in target_prev])
    if len(before_str) > before_limit:
        before_str = before_str[-before_limit:]

    # Take the first k items from the 'after' list
    target_next = after_items[:k]
    after_str = "".join([item["content"] for item in target_next])
    if len(after_str) > after_limit:
        after_str = after_str[:after_limit]

    def replace_page_marker(text):
        return re.sub(
            r'\{(\d+)\}-+',
            r'=============== PAGE NUMBER \1 ===================',
            text
        )

    before_str = replace_page_marker(before_str)
    after_str = replace_page_marker(after_str)

    return before_str, after_str


def clean_text(text):
    if isinstance(text, str):
        return text.replace("\x00", "")
    return text


async def extract_table_metdata(md, company_metadata):
    # ── BATCH SIZE: only N coroutines created at a time ──────────────────────
    # Previously asyncio.gather(*all_80_tasks) created all coroutines at once,
    # keeping 80 half-open HTTP connections to Ollama → "All connection attempts failed".
    # Now we slice into batches of BATCH_SIZE so Ollama never sees more than
    # BATCH_SIZE simultaneous requests queued.
    BATCH_SIZE = 3

    async def handle_table(order_id, table_chunk):
        before, after = await get_neighbor_text(
            md.chunks,
            md.tables,
            table_chunk.start_index,
            table_chunk.end_index
        )
        _context = f"""
        BEFORE TEXT(upto 1400 characters from bottom to top):
        {before}
        =============== MAIN TABLE TO BE PROCESSED ===============
        {table_chunk.content}
        AFTER TEXT(upto 800 characters):
        {after}"
        """
        # Retry with backoff — previously just re-raised on first failure
        for attempt in range(5):
            try:
                llm = await get_llm()
                structured_llm = llm.with_structured_output(TableMetadata)
                chain = TABLE_META_PROMPT | structured_llm
                res: TableMetadata = await chain.ainvoke({"context": _context})
                logging.info(f"Completed Table meta extraction: {table_chunk.start_index}")
                return order_id, table_chunk, res.model_dump()
            except Exception as e:
                wait_time = 2 ** attempt
                logging.warning(
                    f"⚠️  Meta extraction attempt {attempt + 1}/5 failed "
                    f"(table@{table_chunk.start_index}). Retrying in {wait_time}s. Error: {e}"
                )
                await asyncio.sleep(wait_time)
        raise RuntimeError(f"Meta extraction failed after 5 attempts for table@{table_chunk.start_index}")

    sorted_tables = sorted(md.tables, key=lambda x: x.start_index)
    all_results = []

    # Process in explicit batches — never queue more than BATCH_SIZE at once
    for batch_start in range(0, len(sorted_tables), BATCH_SIZE):
        batch = sorted_tables[batch_start: batch_start + BATCH_SIZE]
        batch_num = batch_start // BATCH_SIZE + 1
        total_batches = (len(sorted_tables) + BATCH_SIZE - 1) // BATCH_SIZE
        logging.info(f"📦 Meta batch {batch_num}/{total_batches} ({len(batch)} tables)...")

        batch_tasks = [
            handle_table(batch_start + i, table_chunk)
            for i, table_chunk in enumerate(batch)
        ]
        batch_results = await asyncio.gather(*batch_tasks)
        all_results.extend(batch_results)

        # Small cooldown between batches to let Ollama's connection pool breathe
        if batch_start + BATCH_SIZE < len(sorted_tables):
            await asyncio.sleep(1)

    return all_results


async def summarize_table_chunks(global_context, table_chunks, company_metadata):
    sem = asyncio.Semaphore(3)

    async def handle_table(_meta, _chunk, _hash_id):

        async with sem:
            for attempt in range(5):
                try:
                    llm = await get_llm()
                    structured_llm = llm.with_structured_output(TableSummary)
                    chain = TABLE_SUMMARY_PROMPT | structured_llm
                    res: TableSummary = await chain.ainvoke({
                        "global_context": global_context,
                        "title": _meta['table_title'],
                        "period": _meta['period'],
                        "currency_scale": _meta['currency_scale'],
                        "footnotes": _meta['footnotes'],
                        "headers": _meta['headers'],
                        "markdown_table": _chunk,
                    })
                    # print(f"\n[Table {_hash_id} Summary]: {res.summary}")

                    # FIX: Permanently bind the Currency Scale to the Summary Text
                    summary_with_scale = f"[Reported in: {_meta['currency_scale']}] " + res.summary

                    meta_data = {
                        **company_metadata,
                        "chunk_type": "TABLE",
                        "table_id": _hash_id,
                        "section": "",
                        "keywords": '',
                    }
                    logging.info(f"Completed Table summary extraction: {_hash_id}")
                    return summary_with_scale, meta_data, _hash_id
                except Exception as e:
                    last_exception = e
                    wait_time = 2 ** attempt
                    logging.warning(
                        f"⚠️  Table summary attempt {attempt + 1}/5 failed "
                        f"({_hash_id}). Retrying in {wait_time}s. Error: {e}"
                    )
                    await asyncio.sleep(wait_time)

            logging.error(
                f"❌ Table summary: all retries exhausted ({_hash_id}). "
                f"Last error: {last_exception}"
            )
            raise last_exception

    table_chunks_meta = []
    chunker = TableChunker(chunk_size=10)
    for order_id, chunk, meta in table_chunks:

        # DYNAMIC HEADER EXTRACTION (Handles 3+ row headers)
        lines = chunk.content.strip().split('\n')
        md_header = ""
        for i, line in enumerate(lines):
            # Locate the markdown separator line e.g., |---|---|
            if '|' in line and '-' in line and line.strip().strip('|').replace('-', '').replace(':', '').strip() == '':
                md_header = "\n".join(lines[:i + 1]) + "\n"
                break

        # Fallback if separator logic fails
        if not md_header and len(lines) >= 2 and '|' in lines[1]:
            md_header = "\n".join(lines[:2]) + "\n"

        extracted_chunks = chunker.chunk(chunk.content)
        for chunk_id, _rows in enumerate(extracted_chunks):
            chunk_text = _rows.text

            # Prepend the dynamic header to sub-chunks to prevent context loss
            if chunk_id > 0 and md_header.strip() not in chunk_text:
                chunk_text = md_header + chunk_text

            # Hash Generation for Tables to prevent overwrites
            hash_string = chunk_text.encode('utf-8')
            table_hash = hashlib.md5(hash_string).hexdigest()
            unique_id = f"{company_metadata['stock_symbol']}_{company_metadata['fiscal_year']}_{company_metadata['fiscal_quarter']}_Table_{table_hash}"

            table_chunks_meta.append((meta, chunk_text, unique_id))

    print("=======================SUMMARIES=============================")
    logging.info(f"Total table sub-chunks to summarize: {len(table_chunks_meta)}")

    # ── BATCH SIZE: same fix as extract_table_metdata ─────────────────────────
    BATCH_SIZE = 3
    all_summaries = []

    for batch_start in range(0, len(table_chunks_meta), BATCH_SIZE):
        batch = table_chunks_meta[batch_start: batch_start + BATCH_SIZE]
        batch_num = batch_start // BATCH_SIZE + 1
        total_batches = (len(table_chunks_meta) + BATCH_SIZE - 1) // BATCH_SIZE
        logging.info(f"📦 Summary batch {batch_num}/{total_batches} ({len(batch)} sub-chunks)...")

        batch_tasks = [handle_table(_meta, _chunk, _hash_id) for _meta, _chunk, _hash_id in batch]
        batch_results = await asyncio.gather(*batch_tasks)
        all_summaries.extend(batch_results)

        if batch_start + BATCH_SIZE < len(table_chunks_meta):
            await asyncio.sleep(1)

    documents = [item[0] for item in all_summaries]
    metadatas = [item[1] for item in all_summaries]
    ids = [item[2] for item in all_summaries]
    return documents, metadatas, ids
    # BATCH_SIZE = 5
    # logging.info(f"Starting batched upsert for {len(documents)} tables...")
    # for i in range(0, len(documents), BATCH_SIZE):
    #     batch_end = min(i + BATCH_SIZE, len(documents))
    #     logging.info(f"Upserting batch {i} to {batch_end}...")
    #     chroma_collection.upsert(
    #         documents=documents[i:batch_end],
    #         metadatas=metadatas[i:batch_end],
    #         ids=ids[i:batch_end]
    #     )
    #
    # logging.info("Completed upserting tables")


async def process_text_chunks(md, global_context, company_metadata, chroma_collection):
    markdown_text = f"DOCUMENT CONTEXT: {global_context}\n\n"

    for index, text_chunk in enumerate(sorted(md.chunks, key=lambda x: x.start_index)):
        # FIX 1: Add newlines to prevent words from merging
        markdown_text += text_chunk.text + "\n\n"

    chunker = SemanticChunker(
        embedding_model=ChonkieOpenRouterEmbeddings(model="qwen/qwen3-embedding-8b"),
        min_sentences_per_chunk=3,
        chunk_size=1024,
        min_characters_per_sentence=150
    )
    logging.info("🧠 Semantically chunking the entire document natively...")
    chunks = chunker.chunk(markdown_text)

    documents = [item.text for item in chunks]
    metadatas = [{**company_metadata, "chunk_type": "TEXT", "section": "", "keywords": ""} for _ in range(len(chunks))]
    ids = [
        f"{company_metadata['stock_symbol']}_{company_metadata['fiscal_year']}_{company_metadata['fiscal_quarter']}_TEXT_{hashlib.md5(item.text.encode('utf-8')).hexdigest()}"
        for item in chunks]

    BATCH_SIZE = 10
    logging.info(f"Starting batched upsert for {len(documents)} text...")
    for i in range(0, len(documents), BATCH_SIZE):
        batch_end = min(i + BATCH_SIZE, len(documents))
        chroma_collection.upsert(documents=documents[i:batch_end], metadatas=metadatas[i:batch_end],
                                 ids=ids[i:batch_end])
    logging.info("All text chunks processed and upserted.")


def extract_document_metadata(markdown_text: str) -> dict:
    print("🤖 LLM: Auto-detecting document metadata...")
    llm = ChatOllama(model="gpt-oss:120b-cloud", base_url="https://api.ollama.com", temperature=0)

    prompt = f"""
    Extract the following financial metadata from the provided document text.
    Return ONLY a valid JSON object. Do not include markdown formatting or explanations.

    Required keys:
    - "stock_symbol": string (e.g., "WIPRO", "TCS", "AMZN", or "" if not found)
    - "company_name": string (CRITICAL: Use short, standard names. e.g., "Wipro", NOT "Wipro Limited")
    - "filing_type": string (e.g., "QUARTERLY", "ANNUAL", "10-Q")
    - "fiscal_year": string (CRITICAL: If the report is for the year ended March 31, 2025, the fiscal_year is "2025")
    - "fiscal_quarter": string (e.g., "Q1", "Q2", or "")
    - "country": string (e.g., "INDIA", "USA")

    Text to analyze (First 2000 characters):
    {markdown_text[:2000]}
    """

    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        content = response.content
        match = re.search(r'\{.*\}', content, re.DOTALL)
        if match:
            metadata = json.loads(match.group(0))
            normalized_meta = {k: (v.lower() if isinstance(v, str) else v) for k, v in metadata.items()}
            return normalized_meta
        else:
            raise ValueError("No JSON found in response.")
    except Exception as e:
        print(f"⚠️ Metadata Extraction Failed: {e}. Falling back to default.")
        return {
            "stock_symbol": "UNKNOWN", "company_name": "unknown",
            "filing_type": "UNKNOWN", "fiscal_year": "UNKNOWN",
            "fiscal_quarter": "", "country": "UNKNOWN"
        }


async def process_document_pipeline(file_path, company_metadata, chroma_collection):
    chef = MarkdownChef()
    md_docs = chef.process(file_path)

    logging.info(f"Found {len(md_docs.tables)} tables")
    logging.info(f"Found {len(md_docs.chunks)} text chunks")
    logging.info(f"Found {len(md_docs.code)} code")
    logging.info(f"Found {len(md_docs.images)} images")

    global_file_context = f"{company_metadata['company_name']} {company_metadata['filing_type']} report for {company_metadata['fiscal_year']}"
    if company_metadata['fiscal_quarter']:
        global_file_context += f" and {company_metadata['fiscal_quarter']} Quarter"

    cache_file = f"{company_metadata['company_name']}_{company_metadata['fiscal_year']}_{company_metadata['fiscal_quarter']}_tables_cache.json"

    total_tables = len(md_docs.tables)
    logging.info(f"📊 Document scale: {total_tables} tables, {len(md_docs.chunks)} text chunks")
    logging.info(f"⏱️  Estimated time: {total_tables * 2 // 3 // 60}–{total_tables * 5 // 3 // 60} minutes for LLM processing")

    if os.path.exists(cache_file):
        logging.info(f"♻️ Checkpoint found! Skipping LLMs and loading tables directly from {cache_file}...")
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            documents, metadatas, ids = data["documents"], data["metadatas"], data["ids"]
    else:
        logging.info(f"🤖 No checkpoint found. Running LLM extraction on {total_tables} tables in batches of 3...")
        table_chunks = await extract_table_metdata(md_docs, company_metadata)
        logging.info(f"✅ Metadata done. Starting summarization...")
        documents, metadatas, ids = await summarize_table_chunks(global_file_context, table_chunks, company_metadata)

        logging.info(f"💾 Saving LLM results to {cache_file} checkpoint so you never lose them again...")
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump({"documents": documents, "metadatas": metadatas, "ids": ids}, f, indent=4)
    # ⬇️ UPSERT HAPPENS SAFELY HERE ⬇️
    BATCH_SIZE = 5
    logging.info(f"Starting batched upsert for {len(documents)} tables...")
    for i in range(0, len(documents), BATCH_SIZE):
        batch_end = min(i + BATCH_SIZE, len(documents))
        chroma_collection.upsert(
            documents=documents[i:batch_end],
            metadatas=metadatas[i:batch_end],
            ids=ids[i:batch_end]
        )

    # Process text chunks
    await process_text_chunks(md_docs, global_file_context, company_metadata, chroma_collection)
    logging.info(f"Successfully inserted items.")
    # table_chunks = await extract_table_metdata(md_docs, company_metadata)
    # await summarize_table_chunks(global_file_context, table_chunks, company_metadata, chroma_collection)
    # await process_text_chunks(md_docs, global_file_context, company_metadata, chroma_collection)
    # logging.info(f"Successfully inserted items.")


async def main():
    # 1. Define the list of your local markdown files
    # (Make sure these files are in the same folder as this script)
    files_to_ingest = [
        r"markdowns/infosys_quarterly_report_pre.md",
    ]

    for file_path in files_to_ingest:
        try:
            logging.info(f"\n🚀 Starting ingestion for: {file_path}")

            # 2. Read the file content
            with open(file_path, "r", encoding="utf-8") as f:
                markdown_content = f.read()

            # 3. Auto-detect the company metadata using your LLM function!
            company_metadata = extract_document_metadata(markdown_content)
            logging.info(f"✅ Extracted Metadata for {file_path}: {company_metadata}")

            # 4. Ingest the file into your local ChromaDB
            await process_document_pipeline(file_path, company_metadata, indian_collection)
            logging.info(f"✅ Successfully finished ingesting {file_path}\n")

        except Exception as e:
            logging.error(f"❌ Failed to ingest {file_path}. Error: {e}")


if __name__ == "__main__":
    asyncio.run(main())