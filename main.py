import sys
import json
from pathlib import Path
from workflow import run_workflow


def read_file_input(file_path: str) -> str:
    """Read input from file (CSV, JSON, TXT)"""
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_path.suffix.lower() == ".json":
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return json.dumps(data, indent=2)

    elif file_path.suffix.lower() == ".csv":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    else:  # .txt or any other file
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()


def main():
    print("\n" + "="*80)
    print("OUTLINE GENERATION SYSTEM WITH ITERATIVE HUMAN FEEDBACK")
    print("="*80 + "\n")

    print("Choose input method:")
    print("1. File input (CSV, JSON, TXT)")
    print("2. Raw text input")
    print()

    choice = input("Enter choice (1 or 2): ").strip()

    if choice == "1":
        file_path = input("Enter file path: ").strip()
        try:
            raw_input = read_file_input(file_path)
            print(f"\n[SUCCESS] Loaded file: {file_path}")
        except Exception as e:
            print(f"\n[ERROR] {e}")
            sys.exit(1)

    elif choice == "2":
        print("Enter your text input (press Ctrl+D or Ctrl+Z on Windows to finish, or type END on a new line):")
        print("-" * 80)
        lines = []
        try:
            while True:
                line = input()
                if line.upper() == "END":
                    break
                lines.append(line)
        except EOFError:
            pass
        raw_input = "\n".join(lines).strip()

        if not raw_input:
            print("\n[ERROR] No input provided.")
            sys.exit(1)

    else:
        print("[ERROR] Invalid choice. Please enter 1 or 2.")
        sys.exit(1)

    print("\n" + "="*80)
    print("Starting workflow...")
    print("="*80 + "\n")

    try:
        final_state = run_workflow(raw_input)

        print("\n" + "="*80)
        print("BOOK GENERATION WORKFLOW COMPLETED")
        print("="*80)
        print(f"\nTitle: {final_state.get('title', 'N/A')}")
        print(f"Total Chapters: {len(final_state.get('chapters', []))}")
        print(f"Book Status: {final_state.get('book_approval_status', 'In Progress')}")
        
        final_book_path = final_state.get('final_book_path', '')
        if final_book_path:
            print(f"\n✓ Final Book Generated:")
            print(f"  Location: {final_book_path}")
        
        chapters = final_state.get('chapters', [])
        if chapters:
            print("\n" + "="*80)
            print("GENERATED BOOK CONTENT")
            print("="*80)
            for i, chapter in enumerate(chapters):
                if chapter:
                    print(f"\n\n{'#'*80}")
                    print(f"CHAPTER {i+1}: {final_state.get('chapter_titles', [''])[i]}")
                    print(f"{'#'*80}\n")
                    print(chapter[:1000] + "..." if len(chapter) > 1000 else chapter)
        
        print("\n" + "="*80 + "\n")

    except Exception as e:
        print(f"\n[ERROR] Workflow failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
