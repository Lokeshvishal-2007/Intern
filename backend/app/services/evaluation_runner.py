"""Compare a completed OCR JSON export with page-separated ground truth."""
import argparse
import json
from pathlib import Path
from app.services.evaluation import cer, wer

def evaluate(result_path: Path, ground_truth_path: Path) -> dict:
    pages = json.loads(result_path.read_text(encoding='utf-8'))
    reference = ground_truth_path.read_text(encoding='utf-8').split('\f')
    rows = []
    for index, page in enumerate(pages):
        expected = reference[index] if index < len(reference) else ''
        actual = page.get('text', '')
        rows.append({'page_number': page.get('page_number', index + 1), 'cer': cer(expected, actual),
                     'wer': wer(expected, actual), 'processing_seconds': page.get('elapsed_seconds'),
                     'ocr_confidence': page.get('confidence')})
    timed = [row['processing_seconds'] for row in rows if row['processing_seconds'] is not None]
    confidence = [row['ocr_confidence'] for row in rows if row['ocr_confidence'] is not None]
    return {'pages': rows, 'mean_cer': sum(row['cer'] for row in rows) / max(1, len(rows)),
            'mean_wer': sum(row['wer'] for row in rows) / max(1, len(rows)),
            'mean_processing_seconds_per_page': sum(timed) / max(1, len(timed)),
            'mean_ocr_confidence': sum(confidence) / max(1, len(confidence)) if confidence else None,
            'confidence_is_accuracy': False}

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path, help='OCR JSON output from /api/ocr/text/{task_id}/download')
    parser.add_argument('ground_truth', type=Path, help='UTF-8 reference text, pages separated by form-feed')
    args = parser.parse_args()
    print(json.dumps(evaluate(args.results, args.ground_truth), ensure_ascii=False, indent=2))

if __name__ == '__main__': main()
