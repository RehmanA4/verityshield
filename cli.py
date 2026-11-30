"""Typer CLI entrypoint for VerityShield."""

import os
import sys
import time
from pathlib import Path
from typing import Optional

import typer as ty
from rich.console import Console

from .models import RunResult
from .logging import init_audit_logger, get_audit_logger
from .safety import setup_signal_handlers, check_kill_switch
from .ingest.indexer import ingest_knowledge_base
from .answer.questionnaire import answer_questionnaire
from .write.questionnaire import write_outputs

# Disable Rich progress bars and colors for Windows compatibility
os.environ.setdefault("TERM", "dumb")
os.environ.setdefault("NO_COLOR", "1")

app = ty.Typer(
    name="verityshield",
    help="Autonomous Security Questionnaire Agent",
    add_completion=False,
)
console = Console(color_system=None, force_terminal=False)


@app.command()
def ingest(
    kb_path: Path = ty.Argument(..., help="Path to knowledge base directory"),
    db_path: Path = ty.Option(Path("./chroma_db"), "--db", "-d", help="ChromaDB persist directory"),
    chunk_size: int = ty.Option(512, "--chunk-size", help="Chunk size for semantic chunking"),
    chunk_overlap: int = ty.Option(50, "--chunk-overlap", help="Chunk overlap"),
    force_reindex: bool = ty.Option(False, "--force", "-f", help="Force re-index all files"),
) -> None:
    """Ingest knowledge base documents into vector database."""
    setup_signal_handlers()
    
    if check_kill_switch():
        console.print("[red]Kill switch active (VERITY_KILL=1)[/red]")
        raise ty.Exit(code=1)

    if not kb_path.exists():
        console.print(f"[red]Knowledge base path does not exist: {kb_path}[/red]")
        raise ty.Exit(code=1)

    console.print(f"[blue]Ingesting knowledge base from {kb_path}[/blue]")
    
    # Simple progress indicator without Rich progress bars
    console.print("Processing documents...")
    result = ingest_knowledge_base(
        kb_path=kb_path,
        db_path=db_path,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        force_reindex=force_reindex,
    )
    
    console.print(f"[green]Ingestion complete:[/green] {result.total_files} files, {result.total_chunks} chunks")
    if result.errors:
        console.print(f"[yellow]Errors:[/yellow] {len(result.errors)}")
        for err in result.errors:
            console.print(f"  - {err}")
    if result.guardrail_actions:
        console.print(f"[yellow]Guardrail actions:[/yellow] {len(result.guardrail_actions)}")
        for action in result.guardrail_actions:
            console.print(f"  - {action}")


@app.command()
def answer(
    questionnaire: Path = ty.Argument(..., help="Path to questionnaire Excel file"),
    kb_path: Path = ty.Option(Path("./knowledge_base"), "--kb", help="Knowledge base directory"),
    db_path: Path = ty.Option(Path("./chroma_db"), "--db", "-d", help="ChromaDB persist directory"),
    output: Path = ty.Option(Path("./output/filled.xlsx"), "--out", "-o", help="Output Excel file"),
    audit: Path = ty.Option(Path("./output/audit.jsonl"), "--audit", "-a", help="Audit log file"),
    review: Path = ty.Option(Path("./output/review.html"), "--review", "-r", help="Review HTML file"),
    top_k: int = ty.Option(5, "--top-k", help="Number of chunks to retrieve per question"),
    model: str = ty.Option("qwen/qwen3.8-27b", "--model", help="Groq model to use"),
    timeout: int = ty.Option(300, "--timeout", help="Timeout in seconds"),
    watch: bool = ty.Option(False, "--watch", "-w", help="Watch mode: re-run on file changes"),
) -> None:
    """Answer security questionnaire autonomously."""
    setup_signal_handlers()
    
    if check_kill_switch():
        console.print("[red]Kill switch active (VERITY_KILL=1)[/red]")
        raise ty.Exit(code=1)

    if not questionnaire.exists():
        console.print(f"[red]Questionnaire not found: {questionnaire}[/red]")
        raise ty.Exit(code=1)

    if not kb_path.exists():
        console.print(f"[red]Knowledge base not found: {kb_path}[/red]")
        raise ty.Exit(code=1)

    output.parent.mkdir(parents=True, exist_ok=True)
    audit.parent.mkdir(parents=True, exist_ok=True)
    review.parent.mkdir(parents=True, exist_ok=True)

    logger = init_audit_logger(audit)
    
    def run_pipeline() -> RunResult:
        logger.log_stage("pipeline", "start", metadata={"questionnaire": str(questionnaire), "kb": str(kb_path)})
        
        console.print("Ingesting knowledge base...")
        ingest_result = ingest_knowledge_base(
            kb_path=kb_path,
            db_path=db_path,
        )
        console.print(f"Ingestion complete: {ingest_result.total_files} files, {ingest_result.total_chunks} chunks")
        
        console.print("Answering questionnaire...")
        answers = answer_questionnaire(
            questionnaire_path=questionnaire,
            db_path=db_path,
            top_k=top_k,
            model=model,
        )
        console.print(f"Answered {len(answers)} questions")
        
        console.print("Writing outputs...")
        result = write_outputs(
            questionnaire_path=questionnaire,
            answers=answers,
            output_path=output,
            review_path=review,
        )
        console.print(f"Output written to {output}")
        
        logger.log_stage("pipeline", "complete", metadata=result.model_dump())
        return result

    if watch:
        console.print("[yellow]Watch mode enabled. Press Ctrl+C to stop.[/yellow]")
        try:
            while True:
                if check_kill_switch():
                    console.print("[red]Kill switch activated[/red]")
                    break
                result = run_pipeline()
                _print_summary(result, console)
                console.print("[dim]Waiting for changes...[/dim]")
                time.sleep(10)
        except KeyboardInterrupt:
            console.print("\n[yellow]Watch mode stopped[/yellow]")
    else:
        result = run_pipeline()
        _print_summary(result, console)
        sys.exit(result.exit_code)


@app.command()
def watch(
    questionnaire: Path = ty.Argument(..., help="Path to questionnaire Excel file"),
    kb_path: Path = ty.Option(Path("./knowledge_base"), "--kb", help="Knowledge base directory"),
    db_path: Path = ty.Option(Path("./chroma_db"), "--db", "-d", help="ChromaDB persist directory"),
    output: Path = ty.Option(Path("./output/filled.xlsx"), "--out", "-o", help="Output Excel file"),
    audit: Path = ty.Option(Path("./output/audit.jsonl"), "--audit", "-a", help="Audit log file"),
    review: Path = ty.Option(Path("./output/review.html"), "--review", "-r", help="Review HTML file"),
    interval: int = ty.Option(30, "--interval", "-i", help="Check interval in seconds"),
) -> None:
    """Watch mode: continuously monitor and re-answer questionnaire."""
    console.print("[yellow]Watch mode not fully implemented. Use `answer --watch` instead.[/yellow]")
    raise ty.Exit(code=1)


def _print_summary(result: RunResult, console: Console) -> None:
    console.print("\n[bold]Run Summary[/bold]")
    console.print(f"  Questions: {result.total_questions}")
    console.print(f"  [green]VERIFIED:[/green] {result.verified}")
    console.print(f"  [yellow]NEEDS_REVIEW:[/yellow] {result.needs_review}")
    console.print(f"  [red]UNSUPPORTED:[/red] {result.unsupported}")
    console.print(f"  [red]CONFLICTING:[/red] {result.conflicting}")
    console.print(f"  Contradictions: {result.contradictions_found}")
    console.print(f"  Duration: {result.duration_seconds:.1f}s")
    console.print(f"  Output: {result.output_path}")
    console.print(f"  Audit: {result.audit_path}")
    console.print(f"  Review: {result.review_path}")


if __name__ == "__main__":
    app()