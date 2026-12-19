# Notice reading experiment

Run from the repository root with Python 3.12, Tesseract 5.5.0, eng and hin language packs and the fonts specified by the script. Install the development requirements first.

```sh
python tools/fetch.py
OMP_THREAD_LIMIT=1 python tools/evaluate_ocr.py --originals originals
```

This is a small diagnostic set used for tuning. It cannot estimate accuracy on real photographs, handwriting, or unfamiliar formats. The first 24 rows are clean, generated text images. They vary language, last class, date connector and year. Each is compared against the parsed ground-truth string across every structured field. A correct parse of a misleading message still requires comparison with the official order.

| Input | Exact candidate | Manual entry | Wrong candidate |
| --- | ---: | ---: | ---: |
| English | 12 | 0 | 0 |
| Hindi | 6 | 6 | 0 |

The first run used hin+eng and yielded zero complete candidates. In a sample image, the initial grade 1 became a Latin I or a Hindi danda. Switching Tesseract to eng+hin improved the result without rules that guess ambiguous digits.

The final four rows are real government orders. All four matched their archived SHA-256 pins. As a separate stress test we deliberately skipped that matching step and sent the scans to OCR. Raising PDF rendering from 1800 to 2200 pixels and switching language order improved recovery of both endpoint dates from one order to four. Other extracted dates included spurious years and unrelated references. All four required manual interpretation. The experiment checks that dates appear somewhere in the extracted fields. It does not establish which date is authoritative. The app always uses reviewed rules for known documents.

See [per-case observations](ocr.jsonl) and [negative parser cases](../tests/test_inspect.py). Cloud model output has not been evaluated on this set.
