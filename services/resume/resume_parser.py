import io


def extract_text(filename, content):
    filename = (filename or "").lower()

    if filename.endswith(".pdf"):
        import pypdf

        pdf_file = io.BytesIO(content)
        reader = pypdf.PdfReader(pdf_file)
        text = ""
        extracted_uris = []
        seen_uris = set()
        for page in reader.pages:
            page_text = page.extract_text() or ""
            text += page_text + "\n"
            annots = page.get("/Annots") or []
            for annot_ref in annots:
                try:
                    annot = annot_ref.get_object()
                    action = annot.get("/A")
                    if action:
                        uri = str(action.get_object().get("/URI") or "").strip()
                        if uri.startswith(("http://", "https://")) and uri not in seen_uris:
                            seen_uris.add(uri)
                            extracted_uris.append(uri)
                except Exception:
                    continue
        missing_uris = [u for u in extracted_uris if u not in text]
        if missing_uris:
            text += "\n" + "\n".join(missing_uris) + "\n"
        return text

    if filename.endswith(".docx"):
        raise ValueError("DOCX support is temporarily disabled. Please upload a PDF.")

    raise ValueError("Unsupported file type. Please upload a PDF.")
