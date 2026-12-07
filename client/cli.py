from __future__ import annotations

import argparse
import logging
from pathlib import Path

from client.adb import AdbCapture
from client.cards import detect_cards
from client.collector import Collector
from client.confidence import FieldConfidenceScorer
from client.config import Config
from client.dictionary import HttpDictionary
from client.icons import OpenCvIconMatcher
from client.navigator import TapNavigator
from client.ocr import PaddleOcrEngine
from client.parsers.attack import AttackParser
from client.review import MemoryReviewQueue
from client.store import SqliteLocalStore
from client.templates import load_template
from client.upload import HttpUploader, HmacSigner

logger = logging.getLogger("shuaitu")


class NullEndDetector:
    def is_end(self, frame, marker) -> bool:
        return False


def build_collector(config: Config, board: str) -> tuple[Collector, MemoryReviewQueue]:
    template = load_template(config.boards_dir / f"{board}.json")
    capture = AdbCapture(config.adb_serial)
    queue = MemoryReviewQueue()
    parser = AttackParser(template, PaddleOcrEngine(), OpenCvIconMatcher())
    collector = Collector(
        capture=capture,
        navigator=TapNavigator(capture, {}, NullEndDetector()),
        cards=detect_cards,
        parser=parser,
        dictionary=HttpDictionary(config.knowledge_url),
        scorer=FieldConfidenceScorer(),
        queue=queue,
        template=template,
        threshold=config.confidence_threshold,
        max_cards=config.max_cards_per_board,
        jitter=config.jitter_ms,
    )
    return collector, queue


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(prog="shuaitu-collect")
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--board", default="attack")
    args = ap.parse_args(argv)
    config = Config.load(args.config)
    collector, queue = build_collector(config, args.board)
    collector.sync_dictionary(None)
    collected = collector.collect(args.board)
    logger.info("采集完成，%d 条，待校对 %d 条", len(collected), len(queue.pending()))

    from client.review import create_app

    create_app(queue).run(port=config.review_port, threaded=False)
    final = queue.merge(collected)
    store = SqliteLocalStore(config.store_path)
    try:
        batch_id = store.save_batch(final)
        logger.info("已入库批次 %s，%d 条", batch_id, len(final))
        if final:
            signer = HmacSigner(config.hmac_secret)
            uploader = HttpUploader(config.upload_url, config.upload_key, signer)
            uploader.upload(batch_id, final)
            store.mark_uploaded(batch_id)
            logger.info("已上传批次 %s", batch_id)
    finally:
        store.close()
    return 0
