from app.services.documents.extraction import PageText
from app.services.documents.segmentation import split_paragraphs, split_sentences


def test_paragraphs_keep_page_numbers_and_join_wrapped_lines():
    pages = [PageText(1, "First para line one\nline two with analy-\nsis.\n\nSecond para."),
             PageText(2, "Third para on page two.")]
    paras = split_paragraphs(pages)
    assert [p.page for p in paras] == [1, 1, 2]
    assert paras[0].text == "First para line one line two with analysis."


def test_sentence_split():
    assert split_sentences("One here. Two there! Three?") == ["One here.", "Two there!", "Three?"]
