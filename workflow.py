import json
import os
from typing import Any, Dict
from datetime import datetime
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from database import OutlineDatabase
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from email_service import send_outline_feedback_alert, send_book_review_alert, send_book_ready_alert
from search_service import search_for_outline, search_for_chapter, format_sources_for_prompt

load_dotenv()

db = OutlineDatabase()
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.7)


def load_input(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Load input from file or raw text"""
    state["step"] = "load_input"
    return state


def extract_and_prepare(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: LLM 1 - Extract title and notes, generate outline instructions"""
    state["step"] = "extract_and_prepare"

    raw_input = state.get("raw_input", "")

    prompt = f"""Analyze the following input and extract structured information.

Input:
{raw_input}

Tasks:
1. Extract a clear book title
2. Extract or refine notes for outline generation
3. Generate detailed instructions for an outline generator

Return JSON:
{{
"title": "...",
"notes_on_outline_before": "...",
"outline_instructions": "Detailed instructions for generating a high-quality outline"
}}

Rules:
- If title is missing, infer a strong meaningful title
- Improve clarity of notes
- Instructions must be actionable and specific"""

    response = llm.invoke(prompt)
    content = response.content

    try:
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        json_str = content[json_start:json_end]
        data = json.loads(json_str)
    except (json.JSONDecodeError, ValueError):
        data = {
            "title": "Untitled Book",
            "notes_on_outline_before": raw_input[:200],
            "outline_instructions": f"Create a comprehensive outline for a book based on: {raw_input}"
        }

    state["title"] = data.get("title", "Untitled Book")
    state["notes_on_outline_before"] = data.get("notes_on_outline_before", "")
    state["outline_instructions"] = data.get("outline_instructions", "")

    db.save_instructions(state["workflow_id"], state["outline_instructions"], version=1)
    db.save_state(state["workflow_id"], state, "extract_and_prepare")

    return state


def generate_outline(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: LLM 2 - Generate book outline with source-backed research"""
    state["step"] = "generate_outline"

    title = state.get("title", "")
    outline_instructions = state.get("outline_instructions", "")
    notes = state.get("notes_on_outline_before", "")

    # STEP 1: Search for relevant sources using SerpAPI
    print("\n" + "="*80)
    print("[OUTLINE GENERATION] STEP 1: Searching for relevant sources...")
    print("="*80)
    search_result = search_for_outline(title, notes)
    sources_context = format_sources_for_prompt(search_result)

    # STEP 2: Generate outline with verified sources
    print("\n" + "="*80)
    print("[OUTLINE GENERATION] STEP 2: Generating outline with sources...")
    print("="*80)
    
    prompt = f"""
{sources_context}

You must generate a STRICTLY STRUCTURED book outline. Do NOT deviate from the format.

Book Title:
{title}

Instructions:
{outline_instructions}

-----------------------------------
OUTPUT FORMAT (STRICT - FOLLOW EXACTLY)
-----------------------------------

Chapter 1: <Chapter Title>
1.1 <Subtopic>
1.2 <Subtopic>
1.3 <Subtopic>

Chapter 2: <Chapter Title>
2.1 <Subtopic>
2.2 <Subtopic>
2.3 <Subtopic>

...
Continue same pattern

-----------------------------------
RULES (VERY IMPORTANT)
-----------------------------------
1. ONLY follow the exact format above
2. Do NOT add explanations, paragraphs, or extra text
3. Each chapter must start with: "Chapter X:"
4. Subtopics MUST follow numbering: X.1, X.2, X.3 ...
5. Maintain consistent numbering (no skips)
6. Chapters must be between 10 to 15 unless instructions say otherwise
7. Each chapter must have at least 3–5 subtopics
8. Keep titles concise and meaningful
9. Ensure logical progression between chapters
10. Do NOT use bullet points or any other format

-----------------------------------
STRICT OUTPUT ONLY (NO EXTRA TEXT)
-----------------------------------
"""

    response = llm.invoke(prompt)
    outline = response.content

    state["outline"] = outline
    state["outline_sources"] = search_result  # Store sources for reference
    version = db.get_outline_count(state["workflow_id"]) + 1
    db.save_outline(state["workflow_id"], outline, version=version)
    db.save_state(state["workflow_id"], state, "generate_outline")

    print("[OUTLINE GENERATION] ✅ Outline generated successfully with verified sources")

    return state


def wait_for_human(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Wait for human review and feedback on outline generation"""
    state["step"] = "wait_for_human"

    print("\n" + "="*80)
    print("OUTLINE GENERATED - WAITING FOR YOUR FEEDBACK")
    print("="*80)
    print("\nCurrent Outline:")
    print(state.get("outline", ""))
    print("\n" + "="*80)
    print("\nYour feedback will be analyzed by LLM to:")
    print("1. Decide if outline needs improvement")
    print("2. Update the outline generation instructions if needed")
    print("3. Regenerate with improvements OR approve and move to chapters")
    print("\n" + "="*80)
    print("\nOptions:")
    print("  Type 'APPROVE' - to approve the outline as is")
    print("  OR type feedback - specific improvements you want (will trigger regeneration)")
    print("="*80 + "\n")

    # Send email notification for outline review
    try:
        send_outline_feedback_alert(state.get("title", "Untitled Book"))
        print("[EMAIL] ✓ Outline review notification sent")
    except Exception as e:
        print(f"[EMAIL] ⚠ Could not send notification: {e}")

    feedback = input("Your Feedback: ").strip()

    if feedback.upper() == "APPROVE":
        state["human_feedback"] = "Approved as is"
        print("\n✓ Outline approved! LLM will verify and move to chapter generation...")
    else:
        state["human_feedback"] = feedback if feedback else "No specific feedback"
        print(f"\n✓ Feedback received! LLM will analyze and update instructions...")

    db.save_state(state["workflow_id"], state, "wait_for_human")
    db.save_feedback(state["workflow_id"], state["human_feedback"], "pending")

    return state


def decision_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: LLM 3 - Decide on regeneration or approval and update instructions"""
    state["step"] = "decision_agent"

    outline = state.get("outline", "")
    human_feedback = state.get("human_feedback", "")
    current_instructions = state.get("outline_instructions", "")

    prompt = f"""You are an expert editor and outline specialist.

Current Outline:
{outline}

Human Feedback:
{human_feedback}

Current Outline Instructions:
{current_instructions}

Tasks:
1. Analyze if the outline meets the requirements or needs improvement based on feedback
2. If the feedback says 'Approved as is', set decision to 'approve'
3. If there's specific feedback, decide if outline needs regeneration
4. If regeneration is needed, update the outline instructions to incorporate the feedback

Return JSON:
{{
"decision": "regenerate" or "approve",
"refined_outline_instructions": "Updated instructions incorporating the feedback (only if regenerate)",
"reason": "Brief explanation of the decision"
}}

Rules:
- Be very careful to understand if human approved or wants changes
- If human says 'Approved', decision MUST be 'approve'
- Only regenerate if there's clear feedback indicating improvement needed
- Make instructions specific and actionable for regenerating with improvements"""

    response = llm.invoke(prompt)
    content = response.content

    try:
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        json_str = content[json_start:json_end]
        data = json.loads(json_str)
    except (json.JSONDecodeError, ValueError):
        data = {
            "decision": "approve",
            "reason": "Unable to parse decision"
        }

    state["decision"] = data.get("decision", "approve").lower()
    state["decision_reason"] = data.get("reason", "")

    if state["decision"] == "regenerate":
        refined_instructions = data.get("refined_outline_instructions", "")
        if refined_instructions:
            state["outline_instructions"] = refined_instructions
            print(f"\n[LLM DECISION] Regenerating outline with updated instructions...")
            print(f"Updated Instructions: {refined_instructions}\n")
        version = max(1, db.get_outline_count(state["workflow_id"]))
        db.save_instructions(state["workflow_id"], state["outline_instructions"], version=version + 1)
    else:
        print(f"\n[LLM DECISION] Outline approved! Ready for chapter generation...")

    db.save_state(state["workflow_id"], state, "decision_agent")

    return state


def router(state: Dict[str, Any]) -> str:
    """Route based on outline decision"""
    decision = state.get("decision", "approve").lower()

    if decision == "regenerate":
        print("\n[ROUTER] Decision: REGENERATE - Going back to outline generation...")
        return "generate_outline"
    else:
        print("\n[ROUTER] Decision: APPROVE - Moving to chapter generation...")
        return "extract_chapters"


def extract_chapters(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extract chapter titles and subtopics from outline"""
    state["step"] = "extract_chapters"
    
    outline = state.get("outline", "")
    lines = outline.split("\n")
    chapters_with_subtopics = []
    current_chapter = None
    
    print(f"\n[EXTRACT CHAPTERS] Processing {len(lines)} lines from outline...")
    
    for line_num, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        
        is_main_chapter = False
        
        # Check for "Chapter X" or "Chapter X: Title" format
        if stripped.lower().startswith("chapter "):
            is_main_chapter = True
            print(f"  Line {line_num}: MAIN - {stripped[:60]}")
        # Check for "1. Title" format but NOT "1.1 Title" (subtopic)
        elif stripped and stripped[0].isdigit():
            dot_count = stripped.count(".")
            if dot_count == 1:  # Only one dot means main chapter like "5. Title"
                second_char_idx = 1 if len(stripped) > 1 else 0
                if second_char_idx < len(stripped) and stripped[second_char_idx] == ".":
                    # Found "N. ", check what comes after
                    rest = stripped[2:].strip()
                    if rest and not rest[0].isdigit():  # Should be text, not another number
                        is_main_chapter = True
                        print(f"  Line {line_num}: MAIN - {stripped[:60]}")
                    else:
                        print(f"  Line {line_num}: SUB (digit follows) - {stripped[:60]}")
                else:
                    print(f"  Line {line_num}: SUB (no dot after) - {stripped[:60]}")
            else:
                print(f"  Line {line_num}: SUB ({dot_count} dots) - {stripped[:60]}")
        else:
            print(f"  Line {line_num}: ? - {stripped[:60]}")
        
        if is_main_chapter:
            if current_chapter:
                chapters_with_subtopics.append(current_chapter)
            current_chapter = {"title": stripped, "subtopics": []}
        elif current_chapter and stripped:
            # Add as subtopic
            if any([stripped.startswith(x) for x in ["-", "•", "*"]]) or ("." in stripped[:5]):
                current_chapter["subtopics"].append(stripped)
    
    # Add last chapter
    if current_chapter:
        chapters_with_subtopics.append(current_chapter)
    
    # Fallback
    if not chapters_with_subtopics:
        print("[EXTRACT CHAPTERS] No chapters found! Using fallback...")
        chapters_with_subtopics = [
            {"title": "Chapter 1: Introduction", "subtopics": ["Overview"]}
        ]
    
    state["chapters_with_subtopics"] = chapters_with_subtopics
    state["chapter_titles"] = [ch["title"] for ch in chapters_with_subtopics]
    state["chapters"] = [None] * len(chapters_with_subtopics)
    state["chapter_summaries"] = [""] * len(chapters_with_subtopics)
    state["current_chapter_index"] = 0
    state["total_chapters"] = len(chapters_with_subtopics)
    
    print(f"\n✓ [EXTRACT CHAPTERS] FOUND {len(chapters_with_subtopics)} CHAPTERS")
    for i, ch in enumerate(chapters_with_subtopics):
        print(f"  {i+1}. {ch['title'][:60]}")
    
    db.save_state(state["workflow_id"], state, "extract_chapters")
    return state


def generate_chapter(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Generate individual chapter with source-backed research and previous chapter context"""
    state["step"] = "generate_chapter"
    
    chapter_index = state.get("current_chapter_index", 0)
    chapters_with_subtopics = state.get("chapters_with_subtopics", [])
    title = state.get("title", "")
    total_chapters = state.get("total_chapters", 0)
    
    print(f"\n[GENERATE CHAPTER] Index: {chapter_index}, Total: {total_chapters}")
    
    if chapter_index >= len(chapters_with_subtopics):
        print(f"[GENERATE CHAPTER] ERROR: Index {chapter_index} >= chapters ({len(chapters_with_subtopics)})")
        return state
    
    current_chapter = chapters_with_subtopics[chapter_index]
    current_chapter_title = current_chapter["title"]
    current_subtopics = current_chapter["subtopics"]
    
    print(f"[GENERATE CHAPTER] Now generating: {current_chapter_title[:60]}")
    
    # STEP 1: Search for relevant sources using SerpAPI
    print("\n" + "="*80)
    print(f"[CHAPTER GENERATION] STEP 1: Searching for sources for '{current_chapter_title}'...")
    print("="*80)
    search_result = search_for_chapter(current_chapter_title, title)
    sources_context = format_sources_for_prompt(search_result)
    
    # STEP 2: Build context from previous chapters
    context = ""
    if chapter_index > 0:
        prev_summaries = state.get("chapter_summaries", [])[:chapter_index]
        if any(prev_summaries):
            context = "\n\nContext from previous chapters:\n"
            for i, summary in enumerate(prev_summaries):
                if summary:
                    context += f"Chapter {i+1}: {summary}\n"
    
    # Format subtopics
    subtopics_text = ""
    if current_subtopics:
        subtopics_text = "\nKey Subtopics to Cover:\n"
        for sub in current_subtopics:
            subtopics_text += f"  {sub}\n"
    
    # STEP 3: Generate chapter with verified sources and context
    print("\n" + "="*80)
    print(f"[CHAPTER GENERATION] STEP 2: Generating chapter content with sources...")
    print("="*80)
    
    prompt = f"""{sources_context}

Generate a detailed and well-written chapter for a book.

Book Title: {title}

Chapter {chapter_index + 1} of {total_chapters}:
{current_chapter_title}

{subtopics_text}

{context}

Requirements:
- Write a comprehensive chapter (2000-3000 words)
- Cover all subtopics mentioned above
- IMPORTANT: Use ONLY information from the sources provided above
- Cite the sources when using specific facts
- Maintain consistency with the book's theme and previous chapters
- Use clear headings and subheadings
- Ensure logical flow and progression
- Write in an engaging, professional tone
- If sources don't contain specific information, clearly state that limitation

Please generate the complete chapter content."""

    print(f"[GENERATING] Chapter {chapter_index + 1}/{total_chapters}: {current_chapter_title}")
    
    response = llm.invoke(prompt)
    chapter_content = response.content
    
    state["chapters"][chapter_index] = chapter_content
    state[f"chapter_{chapter_index}_sources"] = search_result  # Store sources for reference
    
    db.save_chapter(
        state["workflow_id"],
        chapter_index,
        current_chapter_title,
        chapter_content,
        chapter_summary="",
        version=1
    )
    db.save_state(state["workflow_id"], state, "generate_chapter")
    
    print(f"[GENERATED] Chapter {chapter_index + 1} complete with verified sources")
    
    return state


def summarize_chapter(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Summarize chapter for context in next chapter"""
    state["step"] = "summarize_chapter"
    
    chapter_index = state.get("current_chapter_index", 0)
    chapters = state.get("chapters", [])
    chapter_titles = state.get("chapter_titles", [])
    
    print(f"[SUMMARIZING] Chapter {chapter_index + 1}: {chapter_titles[chapter_index][:50] if chapter_index < len(chapter_titles) else 'Unknown'}")
    
    if chapter_index >= len(chapters) or not chapters[chapter_index]:
        # No chapter to summarize, just update index
        old_idx = state.get("current_chapter_index", 0)
        state["current_chapter_index"] += 1
        print(f"[SUMMARIZING] Skipped - Index moved from {old_idx} to {state['current_chapter_index']}")
        db.save_state(state["workflow_id"], state, "summarize_chapter")
        return state
    
    chapter_content = chapters[chapter_index]
    chapter_title = chapter_titles[chapter_index] if chapter_index < len(chapter_titles) else ""
    
    prompt = f"""Summarize the following chapter in 2-3 sentences for context in the next chapter.

Chapter Title: {chapter_title}

Chapter Content:
{chapter_content[:1500]}...

Provide a concise summary."""

    response = llm.invoke(prompt)
    summary = response.content
    
    state["chapter_summaries"][chapter_index] = summary
    
    db.update_chapter(
        state["workflow_id"],
        chapter_index,
        chapter_content,
        summary
    )
    
    # Increment for NEXT chapter
    old_idx = state.get("current_chapter_index", 0)
    state["current_chapter_index"] += 1
    new_idx = state["current_chapter_index"]
    
    print(f"[SUMMARIZED] Chapter {old_idx + 1} - Index incremented from {old_idx} to {new_idx}")
    
    db.save_state(state["workflow_id"], state, "summarize_chapter")
    
    return state


def chapter_loop_router(state: Dict[str, Any]) -> str:
    """Route to next chapter or move to book review"""
    current_index = state.get("current_chapter_index", 0)
    total_chapters = state.get("total_chapters", 1)
    chapter_titles = state.get("chapter_titles", [])
    
    print(f"\n[CHAPTER ROUTER] current_index={current_index}, total_chapters={total_chapters}")
    print(f"[CHAPTER ROUTER] Chapters: {[t[:40] for t in chapter_titles]}")
    
    if current_index < total_chapters:
        print(f"[CHAPTER ROUTER] Generating chapter {current_index + 1} of {total_chapters}...")
        return "generate_chapter"
    else:
        print(f"\n✓ [CHAPTER ROUTER] ALL {total_chapters} CHAPTERS GENERATED")
        print(f"[CHAPTER ROUTER] Moving to book review...")
        return "wait_for_book_review"


def wait_for_book_review(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Wait for human review of complete book"""
    state["step"] = "wait_for_book_review"
    
    chapters = state.get("chapters", [])
    chapter_titles = state.get("chapter_titles", [])
    
    print("\n" + "="*100)
    print("COMPLETE BOOK - ALL CHAPTERS WITH CONTENT")
    print("="*100 + "\n")
    
    # Display all chapters with their content
    for i, (title, content) in enumerate(zip(chapter_titles, chapters)):
        if content:
            print(f"\n{'#'*100}")
            print(f"CHAPTER {i+1}: {title}")
            print(f"{'#'*100}\n")
            print(content)
            print("\n")
    
    print("\n" + "="*100)
    print("BOOK REVIEW SECTION")
    print("="*100)
    print("\nYou have reviewed all chapters above.")
    print("\nOptions:")
    print("  Type 'APPROVE' - to approve the entire book")
    print("  OR type your feedback - for improvements needed")
    print("="*100 + "\n")

    # Send email notification for book review
    try:
        send_book_review_alert(state.get("title", "Untitled Book"))
        print("[EMAIL] ✓ Book review notification sent")
    except Exception as e:
        print(f"[EMAIL] ⚠ Could not send notification: {e}")
    
    feedback = input("Your Feedback (or APPROVE): ").strip()
    
    state["book_feedback"] = feedback if feedback else "No specific feedback provided"
    print(f"\n✓ Feedback received. LLM will analyze your input...") 
    
    db.save_book_feedback(
        state["workflow_id"],
        state["book_feedback"],
        "pending_analysis"
    )
    db.save_state(state["workflow_id"], state, "wait_for_book_review")
    
    return state


def generate_word_document(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Generate final Word document with all chapters"""
    state["step"] = "generate_word_document"
    
    title = state.get("title", "Untitled Book")
    chapters = state.get("chapters", [])
    chapter_titles = state.get("chapter_titles", [])
    
    print("\n[GENERATING WORD DOCUMENT] Creating final book document...")
    
    # Create Document
    doc = Document()
    
    # Add title
    title_para = doc.add_paragraph(title)
    title_para.style = 'Heading 1'
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.runs[0]
    title_run.font.size = Pt(24)
    title_run.font.bold = True
    
    # Add generated date
    date_para = doc.add_paragraph(f"Generated on: {datetime.now().strftime('%B %d, %Y')}")
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_para_run = date_para.runs[0]
    date_para_run.font.italic = True
    date_para_run.font.size = Pt(10)
    
    # Add page break
    doc.add_page_break()
    
    # Add table of contents
    toc_heading = doc.add_paragraph("Table of Contents")
    toc_heading.style = 'Heading 2'
    
    for i, chapter_title in enumerate(chapter_titles):
        toc_para = doc.add_paragraph(chapter_title)
        toc_para.style = 'List Bullet'
        toc_para.paragraph_format.left_indent = Inches(0.25)
    
    # Add page break before content
    doc.add_page_break()
    
    # Add chapters
    for i, (chapter_title, chapter_content) in enumerate(zip(chapter_titles, chapters)):
        if chapter_content:
            # Add chapter heading
            chapter_heading = doc.add_paragraph(chapter_title)
            chapter_heading.style = 'Heading 1'
            chapter_heading_run = chapter_heading.runs[0]
            chapter_heading_run.font.size = Pt(16)
            chapter_heading_run.font.bold = True
            
            # Add chapter content
            # Split content by paragraphs
            paragraphs = chapter_content.split('\n')
            for para_text in paragraphs:
                if para_text.strip():
                    para = doc.add_paragraph(para_text.strip())
                    para.paragraph_format.line_spacing = 1.5
                    para.paragraph_format.space_after = Pt(6)
            
            # Add page break between chapters (except last one)
            if i < len(chapters) - 1:
                doc.add_page_break()
    
    # Save document
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Generated_Book_{timestamp}.docx"
    filepath = os.path.join(os.getcwd(), filename)
    
    doc.save(filepath)
    
    state["final_book_path"] = filepath
    
    print(f"\n✓ [WORD DOCUMENT GENERATED] Saved to: {filepath}")
    print(f"✓ Book contains {len(chapters)} chapters")

    # Send email notification for book completion
    try:
        send_book_ready_alert(state.get("title", "Untitled Book"), filepath)
        print("[EMAIL] ✓ Book completion notification sent")
    except Exception as e:
        print(f"[EMAIL] ⚠ Could not send notification: {e}")
    
    db.save_state(state["workflow_id"], state, "generate_word_document")
    
    return state


def analyze_book_feedback(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: LLM 3 - Intelligently analyze book feedback and decide approval"""
    state["step"] = "analyze_book_feedback"
    
    book_feedback = state.get("book_feedback", "")
    chapters = state.get("chapters", [])
    chapter_titles = state.get("chapter_titles", [])
    
    # Create book content summary
    book_content = "\n\n".join([
        f"--- {title} ---\n{content[:500]}..."
        for title, content in zip(chapter_titles, chapters) if content
    ])
    
    prompt = f"""You are an expert book editor assistant. Analyze this human feedback about a book and make an intelligent decision.

Human Feedback:
{book_feedback}

Book Summary:
{book_content[:2000]}...

Your task:
1. Determine if the feedback indicates APPROVAL of the book or if it indicates that CHANGES are needed
2. Look for approval indicators like: "looks good", "great", "approve", "good to go", "ready", "finished", "complete", "no changes", "happy", "satisfied", "excellent", or simple agreement
3. Look for change indicators like: "improve", "change", "better", "modify", "update", "fix", "revise", "edit", "not good", "issues", "problem", or specific critique/feedback
4. If APPROVAL: return decision as "approve"
5. If CHANGES NEEDED: analyze what specific improvements are needed for which chapters

Return JSON:
{{
  "decision": "approve" or "changes",
  "reasoning": "Brief explanation of your decision",
  "improvements": [
    {{
      "chapter_index": 0,
      "chapter_title": "Chapter Title",
      "instructions": "Specific improvement needed"
    }}
  ]
}}"""
    
    response = llm.invoke(prompt)
    content = response.content
    
    try:
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        json_str = content[json_start:json_end]
        analysis = json.loads(json_str)
    except (json.JSONDecodeError, ValueError):
        # Fallback: treat as needs changes if parsing fails
        analysis = {
            "decision": "changes",
            "reasoning": "Could not parse response",
            "improvements": [{"chapter_index": 0, "chapter_title": chapter_titles[0] if chapter_titles else "Chapter 1", "instructions": book_feedback}]
        }
    
    decision = analysis.get("decision", "changes").lower()
    reasoning = analysis.get("reasoning", "")
    
    print(f"\n[LLM ANALYSIS] Decision: {decision.upper()}")
    print(f"[LLM ANALYSIS] Reasoning: {reasoning}")
    
    if decision == "approve":
        state["book_approval_status"] = "approved"
        print("\n✓ Book approved! Proceeding to document generation...")
    else:
        state["book_approval_status"] = "needs_changes"
        state["improvement_plan"] = analysis.get("improvements", [])
        state["current_improvement_index"] = 0
        if state["improvement_plan"]:
            db.save_improvement_plan(state["workflow_id"], {"improvements": state["improvement_plan"]})
        print("\n✓ Changes identified. Proceeding with improvements...")
    
    db.save_state(state["workflow_id"], state, "analyze_book_feedback")
    return state


def review_router(state: Dict[str, Any]) -> str:
    """Route based on book approval status"""
    status = state.get("book_approval_status", "approved")
    
    if status == "approved":
        print("\n[REVIEW ROUTER] Book approved! Generating Word document...")
        return "generate_word_document"
    else:
        print("\n[REVIEW ROUTER] Book needs changes. Analyzing feedback...")
        return "analyze_feedback"


def analyze_feedback(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: LLM 3 - Analyze feedback and create improvement plan"""
    state["step"] = "analyze_feedback"
    
    book_feedback = state.get("book_feedback", "")
    chapters = state.get("chapters", [])
    chapter_titles = state.get("chapter_titles", [])
    
    # Create book content for analysis
    book_content = "\n\n".join([
        f"--- {title} ---\n{content}" 
        for title, content in zip(chapter_titles, chapters) if content
    ])
    
    prompt = f"""You are an expert editor. Analyze the feedback and identify which chapters need improvement.

Book Feedback:
{book_feedback}

Book Content:
{book_content[:3000]}... [truncated]

Tasks:
1. Identify which chapters need improvement
2. Generate specific improvement instructions for each chapter that needs work

Return JSON:
{{
"improvements": [
  {{
    "chapter_index": 0,
    "chapter_title": "Chapter Title",
    "instructions": "Specific instructions for improvement"
  }}
]
}}

Be specific and actionable."""

    response = llm.invoke(prompt)
    content = response.content
    
    try:
        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        json_str = content[json_start:json_end]
        plan = json.loads(json_str)
    except (json.JSONDecodeError, ValueError):
        plan = {
            "improvements": [
                {"chapter_index": 0, "chapter_title": chapter_titles[0], "instructions": book_feedback}
            ]
        }
    
    state["improvement_plan"] = plan.get("improvements", [])
    state["current_improvement_index"] = 0
    
    db.save_improvement_plan(state["workflow_id"], {"improvements": state["improvement_plan"]})
    db.save_state(state["workflow_id"], state, "analyze_feedback")
    
    return state


def apply_improvement(state: Dict[str, Any]) -> Dict[str, Any]:
    """Node: Apply improvements to specific chapters"""
    state["step"] = "apply_improvement"
    
    improvement_plan = state.get("improvement_plan", [])
    current_idx = state.get("current_improvement_index", 0)
    
    if current_idx >= len(improvement_plan):
        state["improvements_complete"] = True
        return state
    
    improvement = improvement_plan[current_idx]
    chapter_index = improvement.get("chapter_index", 0)
    chapter_title = improvement.get("chapter_title", "")
    instructions = improvement.get("instructions", "")
    
    chapter_content = state.get("chapters", [])[chapter_index] if chapter_index < len(state.get("chapters", [])) else ""
    
    if not chapter_content:
        state["current_improvement_index"] = current_idx + 1
        return state
    
    prompt = f"""Rewrite the following chapter with improvements.

Chapter Title:
{chapter_title}

Original Chapter:
{chapter_content[:2000]}...

Improvement Instructions:
{instructions}

Requirements:
- Modify only necessary parts
- Maintain consistency with the rest of the book
- Keep the original structure and theme
- Improve clarity, flow, and engagement

Please generate the revised chapter."""

    response = llm.invoke(prompt)
    revised_content = response.content
    
    # Update chapter
    state["chapters"][chapter_index] = revised_content
    db.update_chapter(
        state["workflow_id"],
        chapter_index,
        revised_content,
        state["chapter_summaries"][chapter_index]
    )
    
    state["current_improvement_index"] = current_idx + 1
    db.save_state(state["workflow_id"], state, "apply_improvement")
    
    return state


def improvement_router(state: Dict[str, Any]) -> str:
    """Route based on improvements status"""
    improvements_complete = state.get("improvements_complete", False)
    improvement_plan = state.get("improvement_plan", [])
    current_idx = state.get("current_improvement_index", 0)
    
    if current_idx < len(improvement_plan):
        return "apply_improvement"
    else:
        print("\n[IMPROVEMENT ROUTER] All improvements applied. Returning to book review...")
        return "wait_for_book_review"


def build_workflow():
    """Build the LangGraph workflow"""
    workflow = StateGraph(dict)

    # Add nodes - Outline stage
    workflow.add_node("load_input", load_input)
    workflow.add_node("extract_and_prepare", extract_and_prepare)
    workflow.add_node("generate_outline", generate_outline)
    workflow.add_node("wait_for_human", wait_for_human)
    workflow.add_node("decision_agent", decision_agent)
    
    # Add nodes - Chapter stage
    workflow.add_node("extract_chapters", extract_chapters)
    workflow.add_node("generate_chapter", generate_chapter)
    workflow.add_node("summarize_chapter", summarize_chapter)
    workflow.add_node("wait_for_book_review", wait_for_book_review)
    workflow.add_node("analyze_book_feedback", analyze_book_feedback)
    workflow.add_node("analyze_feedback", analyze_feedback)
    workflow.add_node("apply_improvement", apply_improvement)
    workflow.add_node("generate_word_document", generate_word_document)

    # Outline stage edges
    workflow.add_edge(START, "load_input")
    workflow.add_edge("load_input", "extract_and_prepare")
    workflow.add_edge("extract_and_prepare", "generate_outline")
    workflow.add_edge("generate_outline", "wait_for_human")
    workflow.add_edge("wait_for_human", "decision_agent")
    
    # Chapter stage edges
    workflow.add_edge("extract_chapters", "generate_chapter")
    workflow.add_edge("generate_chapter", "summarize_chapter")
    workflow.add_edge("wait_for_book_review", "analyze_book_feedback")
    workflow.add_edge("analyze_feedback", "apply_improvement")
    workflow.add_edge("generate_word_document", END)

    # Conditional routing for outline
    workflow.add_conditional_edges("decision_agent", router)
    
    # Conditional routing for chapters
    workflow.add_conditional_edges("summarize_chapter", chapter_loop_router)
    
    # Conditional routing for book feedback analysis
    workflow.add_conditional_edges("analyze_book_feedback", review_router)
    
    # Conditional routing for improvements
    workflow.add_conditional_edges("apply_improvement", improvement_router)

    return workflow.compile()


def run_workflow(raw_input: str) -> Dict[str, Any]:
    """Run the complete workflow"""
    workflow_graph = build_workflow()

    # Create workflow record
    workflow_id = db.create_workflow("Book Generation", raw_input)

    initial_state = {
        "workflow_id": workflow_id,
        "raw_input": raw_input,
        "title": "",
        "notes_on_outline_before": "",
        "outline_instructions": "",
        "outline": "",
        "human_feedback": "",
        "decision": "",
        "refined_outline_instructions": "",
        "decision_reason": "",
        # Chapter stage
        "chapters_with_subtopics": [],
        "chapter_titles": [],
        "chapters": [],
        "chapter_summaries": [],
        "current_chapter_index": 0,
        "total_chapters": 0,
        # Book review stage
        "book_feedback": "",
        "book_approval_status": "",
        "improvement_plan": [],
        "current_improvement_index": 0,
        "improvements_complete": False,
        # Final document
        "final_book_path": "",
        "step": "start"
    }

    db.save_state(workflow_id, initial_state, "start")

    print(f"\n[WORKFLOW] Starting book generation workflow {workflow_id}...")

    final_state = workflow_graph.invoke(initial_state)

    if final_state.get("book_approval_status") == "approved":
        db.update_workflow_status(workflow_id, "completed")
    else:
        db.update_workflow_status(workflow_id, "in_progress")

    return final_state
