import os
from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

# 1. Define your local paths
pdf_path = "pdf_data/airtel_quarterly_report.pdf"  # or "reports/file.pdf" on Linux/Mac
output_path = "markdowns/airtel_quarterly_report.md"
output_dir = os.path.dirname(output_path)

# Ensure the output directory exists
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# 2. Initialize the converter
# This loads the AI models into your RAM/GPU
converter = PdfConverter(
    artifact_dict=create_model_dict()
)

# 3. Run the conversion
print("Starting conversion... this may take a minute.")
rendered = converter(pdf_path)

# 4. Extract text and images
text, metadata, images = text_from_rendered(rendered)

# 5. Save the Markdown file
with open(output_path, "w", encoding="utf-8") as f:
    f.write(text)

# 6. Optional: Save images (important for financial reports with charts)
image_folder = os.path.join(output_dir, "images")
if images:
    os.makedirs(image_folder, exist_ok=True)
    for filename, img in images.items():
        img.save(os.path.join(image_folder, filename))

print(f"Done! Markdown saved to: {output_path}")