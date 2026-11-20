"""Command-line interface: `biolitrag ask`, `biolitrag candidates`, `biolitrag evaluate`."""
from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from biolitrag.pubmed import PubMedClient
from biolitrag.query import to_pubmed_query
from biolitrag.retrieval import BIOMEDICAL_MODEL, DEFAULT_MODEL, get_embedder, rank_articles


def cmd_ask(args: argparse.Namespace) -> None:
    client = PubMedClient(cache_dir=None if args.no_cache else ".cache/pubmed")
    query = args.question if args.raw_query else to_pubmed_query(args.question)
    print(f"\nQuestion:     {args.question}\nPubMed query: {query}\n")

    articles = client.fetch(client.search(query, args.max_results))
    ranked = rank_articles(args.question, articles, get_embedder(args.model), args.top_k)
    if not ranked:
        print("No abstracts were available for retrieval. Try a broader question or --raw-query.")
        return

    print(f"RETRIEVED EVIDENCE ({len(ranked)} of {len(articles)} candidates, model: {args.model})")
    for i, (article, score) in enumerate(ranked, start=1):
        abstract = article.abstract if len(article.abstract) <= 600 else article.abstract[:600] + "..."
        print(f"\n{i}. {article.title}")
        print(f"   {article.authors} | {article.year} | {article.journal}")
        print(f"   PMID {article.pmid} | similarity {score:.3f} | {article.url}")
        print(f"   {abstract}")

    if args.generate:
        from biolitrag.generate import build_prompt, check_citations, generate_answer

        answer = generate_answer(build_prompt(args.question, ranked))
        report = check_citations(answer, [a.pmid for a, _ in ranked])
        print("\nLLM SYNTHESIS\n")
        print(answer)
        print("\nCITATION CHECK")
        print(f"   cited: {', '.join(report.cited) or 'none'}")
        if report.unsupported:
            print(f"   WARNING - cited PMIDs not in the retrieved evidence: {', '.join(report.unsupported)}")
        elif not report.cited:
            print("   WARNING - the answer contains no PMID citations.")
        else:
            print("   OK - every cited PMID is part of the retrieved evidence.")


def cmd_candidates(args: argparse.Namespace) -> None:
    from biolitrag.evaluate import load_benchmark, write_candidates

    write_candidates(load_benchmark(args.benchmark), PubMedClient(), args.output, args.max_results)
    print(f"Wrote candidate pools to {args.output}")


def cmd_evaluate(args: argparse.Namespace) -> None:
    from biolitrag.evaluate import evaluate, load_benchmark

    rankers = {"PubMed relevance order": lambda _q, pool: [a.pmid for a in pool]}
    for model in args.models:
        embedder = get_embedder(model)
        rankers[model.split("/")[-1]] = lambda q, pool, e=embedder: [a.pmid for a, _ in rank_articles(q, pool, e)]

    result = evaluate(load_benchmark(args.benchmark), PubMedClient(), rankers, args.max_results)
    table = result.to_markdown()
    print(table)
    if args.output:
        Path(args.output).write_text("# Retrieval benchmark results\n\n" + table, encoding="utf-8")
        print(f"Saved to {args.output}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="biolitrag", description="Citation-aware retrieval over PubMed abstracts.")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="Retrieve and rank evidence for a question")
    ask.add_argument("question")
    ask.add_argument("--max-results", type=int, default=30, help="PubMed candidates to retrieve")
    ask.add_argument("--top-k", type=int, default=5, help="Abstracts to keep after ranking")
    ask.add_argument("--model", default=DEFAULT_MODEL, help="sentence-transformers model")
    ask.add_argument("--raw-query", action="store_true", help="Send the question to PubMed unchanged")
    ask.add_argument("--generate", action="store_true", help="Synthesise an answer with an LLM")
    ask.add_argument("--no-cache", action="store_true", help="Always query PubMed live")
    ask.set_defaults(func=cmd_ask)

    cand = sub.add_parser("candidates", help="Export candidate pools for relevance annotation")
    cand.add_argument("--benchmark", default="eval/benchmark.jsonl")
    cand.add_argument("--output", default="eval/candidates.md")
    cand.add_argument("--max-results", type=int, default=50)
    cand.set_defaults(func=cmd_candidates)

    ev = sub.add_parser("evaluate", help="Compare rankers on the annotated benchmark")
    ev.add_argument("--benchmark", default="eval/benchmark.jsonl")
    ev.add_argument("--models", nargs="+", default=[DEFAULT_MODEL, BIOMEDICAL_MODEL])
    ev.add_argument("--max-results", type=int, default=50)
    ev.add_argument("--output", default="eval/results.md")
    ev.set_defaults(func=cmd_evaluate)
    return parser


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
