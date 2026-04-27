import re
from bs4 import BeautifulSoup


def clean_markdown_report(text):
    """
    Converts HTML artifacts (tables, images, page numbers) in a mixed Markdown/HTML
    document back into pure, formatted Markdown.
    """

    # --- 1. Fix Escaped Tags ---
    # The source text has &lt;img&gt; but real <table> tags. We normalize them.
    text = text.replace("&lt;img&gt;", "<img>").replace("&lt;/img&gt;", "</img>")
    text = text.replace("&lt;page_number&gt;", "<page_number>").replace("&lt;/page_number&gt;", "</page_number>")

    # --- 2. Convert Images ---
    # Pattern: <img>alt text</img>  ->  ![alt text]()
    text = re.sub(r'<img>(.*?)</img>', r'![\1]()', text, flags=re.IGNORECASE)

    # --- 3. Convert Page Numbers ---
    # Pattern: <page_number>5</page_number>  ->  *Page 5*
    text = re.sub(r'<page_number>(.*?)</page_number>', r'\n\n*Page \1*\n', text, flags=re.IGNORECASE)

    # --- 4. Convert HTML Tables to Markdown ---
    def html_table_to_md(match):
        html_content = match.group(0)
        soup = BeautifulSoup(html_content, 'html.parser')
        rows = soup.find_all('tr')

        if not rows:
            return ""

        # --- Grid Logic for Rowspan/Colspan ---
        # Markdown tables don't support rowspan/colspan natively.
        # We must flatten the table into a grid of text strings.

        # 1. Determine dimensions and initialize grid
        grid = {}  # Map (row_index, col_index) -> text
        occupied_cells = {}  # Map row_index -> set(occupied_col_indices)
        max_cols = 0

        for r_idx, row in enumerate(rows):
            if r_idx not in occupied_cells: occupied_cells[r_idx] = set()

            cells = row.find_all(['td', 'th'])
            c_idx = 0

            for cell in cells:
                # Skip columns already filled by a previous row's rowspan
                while c_idx in occupied_cells[r_idx]:
                    c_idx += 1

                # Clean text: remove internal newlines which break MD tables
                cell_text = cell.get_text(" ", strip=True).replace("\n", " ")

                colspan = int(cell.get('colspan', 1))
                rowspan = int(cell.get('rowspan', 1))

                # Place text in the primary cell
                grid[(r_idx, c_idx)] = cell_text

                # Mark spanned area as occupied and fill with empty strings
                for r in range(rowspan):
                    for c in range(colspan):
                        target_r = r_idx + r
                        target_c = c_idx + c

                        # Initialize set if needed
                        if target_r not in occupied_cells: occupied_cells[target_r] = set()

                        # Mark as occupied
                        occupied_cells[target_r].add(target_c)

                        # Fill specific spanned cells with empty string (except the primary)
                        if not (r == 0 and c == 0):
                            grid[(target_r, target_c)] = ""

                # Advance column pointer by the width of this cell
                c_idx += colspan

            max_cols = max(max_cols, c_idx)

        # --- Build Markdown String ---
        md_lines = []

        # Row 0: Header
        header_row = [grid.get((0, c), "") for c in range(max_cols)]
        md_lines.append("| " + " | ".join(header_row) + " |")

        # Row 1: Separator
        md_lines.append("| " + " | ".join(["---"] * max_cols) + " |")

        # Row 2+: Data
        for r in range(1, len(rows)):
            row_data = [grid.get((r, c), "") for c in range(max_cols)]
            md_lines.append("| " + " | ".join(row_data) + " |")

        return "\n" + "\n".join(md_lines) + "\n"

    # Regex to find table blocks (dotall enables capturing newlines inside table)
    text = re.sub(r'<table.*?>.*?</table>', html_table_to_md, text, flags=re.DOTALL | re.IGNORECASE)

    return text

# --- Example Usage ---
with open("markdowns/airtel_quarterly_report.md", encoding="utf-8") as f:
    text = clean_markdown_report(f.read())

with open("markdowns/airtel_quarterly_report_pre.md", "w", encoding="utf-8") as f:
    f.write(text)
