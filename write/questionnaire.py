"""Excel writer with structure preservation and HTML review generator."""

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime

from ..models import Answer, QuestionnaireRow, RunResult, Classification
from ..parse.questionnaire import parse_questionnaire, parse_questionnaire_with_structure
from ..logging import get_audit_logger


CLASSIFICATION_COLORS = {
    Classification.VERIFIED: "C6EFCE",      # Green
    Classification.NEEDS_REVIEW: "FFEB9C",  # Yellow
    Classification.UNSUPPORTED: "FFC7CE",   # Red
    Classification.CONFLICTING: "FF6B6B",   # Dark Red
}


CLASSIFICATION_FONTS = {
    Classification.VERIFIED: "006100",
    Classification.NEEDS_REVIEW: "9C6500",
    Classification.UNSUPPORTED: "9C0006",
    Classification.CONFLICTING: "9C0006",
}


def write_outputs(
    questionnaire_path: Path,
    answers: List[Answer],
    output_path: Path,
    review_path: Path,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> RunResult:
    logger = get_audit_logger()
    start_time = datetime.utcnow()
    
    if progress_callback:
        progress_callback("Loading original questionnaire...")
    
    rows, wb = parse_questionnaire_with_structure(questionnaire_path)
    
    answer_map = {a.question_id: a for a in answers}
    
    if progress_callback:
        progress_callback("Writing answers to Excel...")
    
    for row in rows:
        answer = answer_map.get(row.question_id)
        if not answer:
            continue
        
        sheet = wb[row.sheet_name]
        target_row = row.row_idx
        
        ans_col = _find_answer_column(sheet, target_row)
        if ans_col is None:
            ans_col = sheet.max_column + 1
        
        cell = sheet.cell(row=target_row, column=ans_col, value=answer.answer)
        
        color = CLASSIFICATION_COLORS.get(answer.classification, "FFFFFF")
        font_color = CLASSIFICATION_FONTS.get(answer.classification, "000000")
        
        cell.fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
        cell.font = Font(color=font_color, bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        
        classification_cell = sheet.cell(row=target_row, column=ans_col + 1, value=answer.classification.value)
        classification_cell.fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
        classification_cell.font = Font(color=font_color, bold=True)
        
        evidence_cell = sheet.cell(row=target_row, column=ans_col + 2, value=_format_evidence(answer.citations))
        evidence_cell.alignment = Alignment(wrap_text=True, vertical="top")
        evidence_cell.font = Font(size=9, color="666666")
        
        if answer.contradictions:
            contra_cell = sheet.cell(row=target_row, column=ans_col + 3, value="; ".join(answer.contradictions))
            contra_cell.fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
            contra_cell.font = Font(color="FFFFFF", bold=True)
            contra_cell.alignment = Alignment(wrap_text=True, vertical="top")
    
    if progress_callback:
        progress_callback("Saving filled questionnaire...")
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    
    if progress_callback:
        progress_callback("Generating review HTML...")
    
    _generate_review_html(answers, review_path, questionnaire_path.name)
    
    duration = (datetime.utcnow() - start_time).total_seconds()
    
    verified = sum(1 for a in answers if a.classification == Classification.VERIFIED)
    needs_review = sum(1 for a in answers if a.classification == Classification.NEEDS_REVIEW)
    unsupported = sum(1 for a in answers if a.classification == Classification.UNSUPPORTED)
    conflicting = sum(1 for a in answers if a.classification == Classification.CONFLICTING)
    contradictions = sum(len(a.contradictions) for a in answers)
    
    exit_code = 0
    if conflicting > 0:
        exit_code = 2
    elif unsupported > 0 or needs_review > 0:
        exit_code = 1
    
    result = RunResult(
        questionnaire_path=str(questionnaire_path),
        knowledge_base_path="",
        output_path=str(output_path),
        audit_path="",
        review_path=str(review_path),
        total_questions=len(answers),
        verified=verified,
        needs_review=needs_review,
        unsupported=unsupported,
        conflicting=conflicting,
        contradictions_found=contradictions,
        duration_seconds=duration,
        exit_code=exit_code,
    )
    
    if logger:
        logger.log_stage("write", "complete", output_data=result.model_dump())
    
    return result


def _find_answer_column(sheet, row: int) -> Optional[int]:
    for col in range(1, sheet.max_column + 1):
        cell = sheet.cell(row=1, column=col)  # Check header row
        if cell.value and "answer" in str(cell.value).lower():
            return col
    return None


def _format_evidence(citations: List) -> str:
    if not citations:
        return "No evidence"
    
    lines = []
    for c in citations[:3]:
        source = c.source.split("/")[-1] if c.source else "unknown"
        content = c.excerpt[:200].replace("\n", " ") if c.excerpt else ""
        lines.append(f"[{source}] {content}")
    
    return "\n".join(lines)


def _generate_review_html(answers: List[Answer], review_path: Path, questionnaire_name: str) -> None:
    review_path.parent.mkdir(parents=True, exist_ok=True)
    
    flagged = [a for a in answers if a.classification in (Classification.NEEDS_REVIEW, Classification.UNSUPPORTED, Classification.CONFLICTING) or a.contradictions]
    
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>VerityShield Review - {questionnaire_name}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{ color: #1a1a2e; }}
        .summary {{ display: flex; gap: 20px; margin-bottom: 30px; flex-wrap: wrap; }}
        .stat {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); min-width: 150px; }}
        .stat.verified {{ border-left: 4px solid #28a745; }}
        .stat.needs-review {{ border-left: 4px solid #ffc107; }}
        .stat.unsupported {{ border-left: 4px solid #dc3545; }}
        .stat.conflicting {{ border-left: 4px solid #8b0000; }}
        .stat-value {{ font-size: 32px; font-weight: bold; }}
        .stat-label {{ color: #666; font-size: 14px; }}
        .question-card {{ background: white; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; overflow: hidden; }}
        .question-header {{ padding: 16px 20px; border-bottom: 1px solid #eee; display: flex; justify-content: space-between; align-items: center; }}
        .question-header.verified {{ background: #f0fff0; }}
        .question-header.needs-review {{ background: #fffde7; }}
        .question-header.unsupported {{ background: #fff0f0; }}
        .question-header.conflicting {{ background: #fff0f0; }}
        .badge {{ padding: 4px 12px; border-radius: 16px; font-size: 12px; font-weight: bold; text-transform: uppercase; }}
        .badge-verified {{ background: #d4edda; color: #155724; }}
        .badge-needs-review {{ background: #fff3cd; color: #856404; }}
        .badge-unsupported {{ background: #f8d7da; color: #721c24; }}
        .badge-conflicting {{ background: #f5c6cb; color: #721c24; }}
        .question-body {{ padding: 20px; }}
        .question-text {{ font-size: 16px; font-weight: 500; margin-bottom: 16px; color: #1a1a2e; }}
        .answer {{ background: #f8f9fa; padding: 16px; border-radius: 6px; margin-bottom: 16px; }}
        .answer-label {{ font-weight: bold; color: #666; font-size: 13px; text-transform: uppercase; margin-bottom: 8px; }}
        .evidence {{ margin-top: 16px; }}
        .evidence-item {{ background: #f8f9fa; padding: 12px; border-radius: 6px; margin-bottom: 8px; font-size: 13px; border-left: 3px solid #007bff; }}
        .evidence-source {{ font-weight: bold; color: #007bff; margin-bottom: 4px; }}
        .contradiction {{ background: #f8d7da; border: 1px solid #f5c6cb; padding: 12px; border-radius: 6px; margin-top: 16px; }}
        .contradiction-title {{ font-weight: bold; color: #721c24; margin-bottom: 8px; }}
        .metadata {{ color: #999; font-size: 12px; margin-top: 16px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🛡️ VerityShield Review</h1>
        <p>Questionnaire: <strong>{questionnaire_name}</strong> | Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</p>
        
        <div class="summary">
            <div class="stat verified">
                <div class="stat-value">{sum(1 for a in answers if a.classification == Classification.VERIFIED)}</div>
                <div class="stat-label">VERIFIED</div>
            </div>
            <div class="stat needs-review">
                <div class="stat-value">{sum(1 for a in answers if a.classification == Classification.NEEDS_REVIEW)}</div>
                <div class="stat-label">NEEDS REVIEW</div>
            </div>
            <div class="stat unsupported">
                <div class="stat-value">{sum(1 for a in answers if a.classification == Classification.UNSUPPORTED)}</div>
                <div class="stat-label">UNSUPPORTED</div>
            </div>
            <div class="stat conflicting">
                <div class="stat-value">{sum(1 for a in answers if a.classification == Classification.CONFLICTING)}</div>
                <div class="stat-label">CONFLICTING</div>
            </div>
        </div>
        
        <h2>Flagged Questions ({len(flagged)})</h2>
"""
    
    for answer in flagged:
        cls = answer.classification.value.lower().replace("_", "-")
        html += f"""
        <div class="question-card">
            <div class="question-header {cls}">
                <span class="badge badge-{cls}">{answer.classification.value}</span>
                <span>{answer.question_id}</span>
            </div>
            <div class="question-body">
                <div class="question-text">{answer.question_text}</div>
                <div class="answer">
                    <div class="answer-label">Answer</div>
                    <div>{answer.answer}</div>
                </div>
"""
        
        if answer.citations:
            html += '<div class="evidence"><div class="answer-label">Evidence</div>'
            for c in answer.citations:
                source = c.source.split("/")[-1] if c.source else "unknown"
                content = c.excerpt[:500].replace("\n", "<br>") if c.excerpt else ""
                html += f'<div class="evidence-item"><div class="evidence-source">{source}</div><div>{content}</</div></div>'
            html += '</div>'
        
        if answer.contradictions:
            html += '<div class="contradiction"><div class="contradiction-title">⚠️ Contradictions Detected</div>'
            for c in answer.contradictions:
                html += f'<div>{c}</div>'
            html += '</div>'
        
        html += f"""
                <div class="metadata">
                    Confidence: {answer.confidence:.0%} | Type: {answer.question_type.value}
                </div>
            </div>
        </div>
"""
    
    html += """
    </div>
</body>
</html>
"""
    
    review_path.write_text(html, encoding="utf-8")

