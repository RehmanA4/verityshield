"""Excel questionnaire parser with structure preservation."""

import openpyxl
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.styles import Font, Fill, Alignment, Border, PatternFill
from pathlib import Path
from typing import List, Dict, Any, Optional
import uuid

from ..models import QuestionnaireRow, QuestionType


def detect_question_type(cell_value: str, options: List[str]) -> QuestionType:
    if not cell_value:
        return QuestionType.FREE_TEXT
    
    cell_lower = cell_value.lower().strip()
    
    if any(kw in cell_lower for kw in ["yes/no", "yes or no", "true/false", "true or false"]):
        return QuestionType.YES_NO
    
    if options and len(options) > 1:
        if "select all" in cell_lower or "choose all" in cell_lower:
            return QuestionType.MULTI_CHOICE
        return QuestionType.SINGLE_CHOICE
    
    if any(kw in cell_lower for kw in ["number", "count", "percentage", "amount", "how many"]):
        return QuestionType.NUMERIC
    
    return QuestionType.FREE_TEXT


def extract_options(sheet: Worksheet, row: int, question_col: int) -> List[str]:
    options = []
    for col in range(question_col + 1, min(question_col + 10, sheet.max_column + 1)):
        cell = sheet.cell(row=row, column=col)
        if cell.value and str(cell.value).strip():
            options.append(str(cell.value).strip())
        else:
            break
    return options


def get_cell_style(cell) -> Dict[str, Any]:
    style = {}
    if cell.font:
        style["font"] = {
            "bold": cell.font.bold,
            "italic": cell.font.italic,
            "color": cell.font.color.rgb if cell.font.color else None,
        }
    if cell.fill and isinstance(cell.fill, PatternFill):
        style["fill"] = {
            "pattern": cell.fill.patternType,
            "fgColor": cell.fill.fgColor.rgb if cell.fill.fgColor else None,
        }
    if cell.alignment:
        style["alignment"] = {
            "horizontal": cell.alignment.horizontal,
            "vertical": cell.alignment.vertical,
            "wrap_text": cell.alignment.wrap_text,
        }
    if cell.border:
        style["border"] = {
            "left": cell.border.left.style if cell.border.left else None,
            "right": cell.border.right.style if cell.border.right else None,
            "top": cell.border.top.style if cell.border.top else None,
            "bottom": cell.border.bottom.style if cell.border.bottom else None,
        }
    return style


def get_merged_cells(sheet: Worksheet, row: int, col: int) -> List[str]:
    merged = []
    for merge_range in sheet.merged_cells.ranges:
        if merge_range.min_row <= row <= merge_range.max_row and merge_range.min_col <= col <= merge_range.max_col:
            merged.append(str(merge_range))
    return merged


def parse_questionnaire(file_path: Path) -> List[QuestionnaireRow]:
    wb = openpyxl.load_workbook(file_path, data_only=False)
    rows = []
    
    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        
        question_col = None
        for col in range(1, min(5, sheet.max_column + 1)):
            header = sheet.cell(row=1, column=col).value
            if header:
                header_lower = str(header).lower().strip()
                # Exact match first
                if header_lower in ["question", "questions"]:
                    question_col = col
                    break
                # Then partial matches (but not "question id")
                if any(kw in header_lower for kw in ["query", "requirement", "control"]) and "id" not in header_lower:
                    question_col = col
                    break
        
        if question_col is None:
            question_col = 1
        
        for row_idx in range(2, sheet.max_row + 1):
            cell = sheet.cell(row=row_idx, column=question_col)
            if not cell.value or not str(cell.value).strip():
                continue
            
            question_text = str(cell.value).strip()
            question_id = f"{sheet_name}_{row_idx}"
            
            id_cell = sheet.cell(row=row_idx, column=1)
            if id_cell.value and str(id_cell.value).strip():
                question_id = str(id_cell.value).strip()
            
            options = extract_options(sheet, row_idx, question_col)
            q_type = detect_question_type(question_text, options)
            
            existing_answer = None
            for col in range(question_col + 1, sheet.max_column + 1):
                ans_cell = sheet.cell(row=row_idx, column=col)
                if ans_cell.value and str(ans_cell.value).strip():
                    existing_answer = str(ans_cell.value).strip()
                    break
            
            style = get_cell_style(cell)
            merged = get_merged_cells(sheet, row_idx, question_col)
            
            rows.append(QuestionnaireRow(
                row_idx=row_idx,
                sheet_name=sheet_name,
                question_id=question_id,
                question_text=question_text,
                question_type=q_type,
                options=options,
                existing_answer=existing_answer,
                style=style,
                merged_cells=merged,
            ))
    
    return rows


def parse_questionnaire_with_structure(file_path: Path) -> tuple[List[QuestionnaireRow], openpyxl.Workbook]:
    rows = parse_questionnaire(file_path)
    wb = openpyxl.load_workbook(file_path, data_only=False)
    return rows, wb

class QuestionnaireParser:
    """Wrapper class for CLI compatibility."""
    
    def parse(self, file_path: Path) -> List[QuestionnaireRow]:
        return parse_questionnaire(file_path)
    
    def parse_with_structure(self, file_path: Path) -> tuple[List[QuestionnaireRow], openpyxl.Workbook]:
        return parse_questionnaire_with_structure(file_path)
