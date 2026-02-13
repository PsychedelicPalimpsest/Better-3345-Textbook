import os
import sys
import time
import argparse
import glob
import concurrent.futures
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# Configuration
SYSTEM_PROMPT_PATH = "system_prompts/notegen.md"
DEFAULT_MODEL = "gemini-2.0-flash" 

def get_system_instruction():
    if os.path.exists(SYSTEM_PROMPT_PATH):
        return open(SYSTEM_PROMPT_PATH, "r").read()
    else:
        print(f"Warning: {SYSTEM_PROMPT_PATH} not found. Using default.", file=sys.stderr)
        return "You are an expert academic text converter."

def process_file(client: genai.Client, file_path: str, output_dir: str, model_name: str):
    filename = os.path.basename(file_path)
    print(f"----------------------------------------------------------------", file=sys.stderr)
    print(f"Processing: {filename}", file=sys.stderr)
    
    try:
        # Upload the file
        print(f"  - Uploading to Gemini...", file=sys.stderr)
        # using the file path directly for upload
        uploaded_file = client.files.upload(file=file_path)
        print(f"  - Uploaded. URI: {uploaded_file.uri}", file=sys.stderr)

        # Wait for processing if necessary (PDFs usually process quickly, but good to check)
        while uploaded_file.state.name == "PROCESSING":
            print(f"  - Processing file... {uploaded_file.state.name}", file=sys.stderr)
            time.sleep(2)
            uploaded_file = client.files.get(name=uploaded_file.name)
        
        if uploaded_file.state.name == "FAILED":
            print(f"  - Error: File processing failed on server side.", file=sys.stderr)
            return

        print(f"  - Generating content (Model: {model_name})...", file=sys.stderr)
        
        prompt = (
            "These are handwritten lecture notes. "
            "Your task is to decipher the handwriting and convert the content into a comprehensive "
            "textbook chapter following the exact format specified in the system instructions. "
            "Pay special attention to mathematical formulas and diagrams if present. "
            "If the notes contain multiple distinct topics, organize them into logical sections."
        )

        response = client.models.generate_content(
            model=model_name,
            config=types.GenerateContentConfig(
                system_instruction=get_system_instruction(),
                thinking_config=types.ThinkingConfig(include_thoughts=True),
            ),
            contents=[uploaded_file, prompt]
        )
        
        if not response.text:
            print(f"  - Warning: No text returned for {filename}", file=sys.stderr)
            return

        # Determine output path
        # We try to organize by filename in the output directory
        name_without_ext = os.path.splitext(filename)[0]
        output_subdir = os.path.join(output_dir) 
        os.makedirs(output_subdir, exist_ok=True)
        output_path = os.path.join(output_subdir, f"{name_without_ext}.md")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(response.text)
            
        print(f"  - Success! Saved to: {output_path}", file=sys.stderr)

    except Exception as e:
        print(f"  - Error processing {filename}: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()

def main():
    parser = argparse.ArgumentParser(description="Convert handwritten PDF notes to Notegen format.")
    parser.add_argument("input_dir", help="Directory containing PDF files")
    parser.add_argument("--output_dir", default="notes/handwritten", help="Directory to save output markdown files")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini model to use (default: gemini-2.0-flash)")
    parser.add_argument("--workers", type=int, default=4, help="Number of parallel workers (default: 4)")

    args = parser.parse_args()
    
    # Validate input directory
    if not os.path.isdir(args.input_dir):
        print(f"Error: Input directory '{args.input_dir}' not found.", file=sys.stderr)
        sys.exit(1)

    # Clean up input path string
    input_path = os.path.abspath(args.input_dir)
    
    # Initialize Client
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY environment variable not found.", file=sys.stderr)
        sys.exit(1)
        
    client = genai.Client(api_key=api_key)

    # Find PDFs
    pdf_files = glob.glob(os.path.join(input_path, "*.pdf"))
    if not pdf_files:
        print(f"No .pdf files found in {input_path}", file=sys.stderr)
        sys.exit(0)

    print(f"Found {len(pdf_files)} PDF files in {input_path}", file=sys.stderr)

    # Process files
    # Using ThreadPoolExecutor for parallel processing
    print(f"Starting parallel processing with {args.workers} workers...", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(process_file, client, pdf_file, args.output_dir, args.model): pdf_file for pdf_file in pdf_files}
        
        for future in concurrent.futures.as_completed(futures):
            pdf_file = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"Unhandled error processing {os.path.basename(pdf_file)}: {e}", file=sys.stderr)

if __name__ == "__main__":
    main()
