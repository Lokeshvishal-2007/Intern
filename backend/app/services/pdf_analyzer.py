import fitz

def analyze_document(path: str) -> list[dict]:
    result = []
    with fitz.open(path) as doc:
        for index, page in enumerate(doc):
            text = page.get_text('text').strip()
            usable = len(text) >= 20 and sum(ch.isalnum() for ch in text) >= 8
            image_area = 0.0
            for image in page.get_images(full=True):
                for rect in page.get_image_rects(image[0]):
                    image_area += (rect & page.rect).get_area()
            coverage = min(1.0, image_area / max(1.0, page.rect.get_area()))
            has_large_image = coverage >= 0.25
            kind = 'mixed' if (usable and has_large_image) or (text and not usable) else ('text' if usable else 'image')
            result.append({'page_number': index + 1, 'width': page.rect.width, 'height': page.rect.height,
                           'kind': kind, 'needs_ocr': not usable or has_large_image,
                           'text_characters': len(text), 'image_coverage': round(coverage, 3)})
    return result
