import pymupdf
import pytest

from ai.errors import AIError
from ai.pdf import extract_pages
from ai.tests.helpers import make_pdf


def test_text_is_read_with_page_numbers():
    pdf = extract_pages(make_pdf(["Arrays and lists", "Recursion", "Trees"]))
    assert pdf.page_count == 3 and pdf.pages_read == 3
    assert [p.number for p in pdf.pages] == [1, 2, 3]
    assert "Recursion" in pdf.pages[1].text


def test_only_the_first_pages_are_read_when_limited():
    pdf = extract_pages(make_pdf([f"page {i}" for i in range(1, 6)]), max_pages=2)
    assert pdf.page_count == 5 and pdf.pages_read == 2


def test_blank_pages_keep_their_numbers():
    pdf = extract_pages(make_pdf(["first", "", "third"]))
    assert [(p.number, bool(p.text)) for p in pdf.pages] == [(1, True), (2, False), (3, True)]


@pytest.mark.parametrize("data", [b"hello, not a pdf", b"%PDF-1.7 this is not really a pdf"])
def test_not_a_pdf_is_invalid_file(data):
    with pytest.raises(AIError) as err:
        extract_pages(data)
    assert (err.value.status, err.value.code) == (400, "INVALID_FILE")


def test_password_protected_pdf_is_invalid_file():
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret syllabus")
    data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner")
    with pytest.raises(AIError) as err:
        extract_pages(data)
    assert err.value.code == "INVALID_FILE" and "password" in err.value.message


def test_pdf_without_text_is_rejected():
    with pytest.raises(AIError) as err:
        extract_pages(make_pdf(["", "", ""]))
    assert (err.value.status, err.value.code) == (422, "NO_TEXT_IN_PDF")
    assert err.value.details == ["pages with text: 0 of 3"]
