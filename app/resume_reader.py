def read_resume(file_name, data):
    if file_name.lower().endswith(".pdf"):
        import pymupdf

        with pymupdf.open(stream=data, filetype="pdf") as document:
            return " ".join(page.get_text() for page in document)
    return data.decode("utf-8", errors="ignore")
