from __future__ import annotations

import argparse

from app.worldview.retrieval.index_builder import build_all_indexes, build_pack_index


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild RAG-lite chunk indexes")
    parser.add_argument(
        "--pack",
        dest="pack_id",
        default=None,
        help="Optional pack_id (e.g. cambridge_1820_1914). If omitted, build all MVP packs.",
    )
    args = parser.parse_args()

    if args.pack_id:
        chunks = build_pack_index(args.pack_id)
        print(f"Built {len(chunks)} chunks for {args.pack_id}")
        return

    results = build_all_indexes()
    for pack_id, count in results.items():
        print(f"Built {count} chunks for {pack_id}")


if __name__ == "__main__":
    main()
