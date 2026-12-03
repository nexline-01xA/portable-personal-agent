"""Bounded text extraction for user-selected documents; never follows document instructions."""
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))

def read_document(path,limit=50000):
    path=Path(path)
    if path.stat().st_size>20_000_000:raise ValueError('Document exceeds the 20 MB reading limit')
    if path.suffix.lower()=='.pdf':
        try:from pypdf import PdfReader
        except ImportError as exc:raise ValueError('PDF reader is unavailable; install the bundled requirements') from exc
        reader=PdfReader(str(path))
        if reader.is_encrypted:raise ValueError('Unlock the PDF before reading it')
        chunks=[];length=0
        for page in reader.pages[:40]:
            text=page.extract_text() or '';chunks.append(text);length+=len(text)
            if length>=limit:break
        content='\n\n'.join(chunks)
        if not content.strip():raise ValueError('No text found. This PDF may need OCR; image-only OCR is not installed.')
        return {'text':content[:limit],'truncated':len(content)>limit or len(reader.pages)>40,'pages':len(reader.pages),'path':str(path)}
    if path.suffix.lower()=='.docx':
        with zipfile.ZipFile(path) as z:
            entry=z.getinfo('word/document.xml')
            if entry.file_size>5_000_000:raise ValueError('Expanded document XML exceeds the limit')
            root=ElementTree.fromstring(z.read(entry))
        ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        content='\n'.join(''.join(node.itertext()) for node in root.findall('.//w:t',ns))
    else:
        with path.open('rb') as f:raw=f.read(limit*4+1)
        if b'\x00' in raw:raise ValueError('Binary file cannot be previewed')
        content=raw.decode('utf-8',errors='replace')
    return {'text':content[:limit],'truncated':len(content)>limit,'path':str(path)}
