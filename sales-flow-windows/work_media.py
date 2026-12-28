"""Portfolio media. Source bytes never become preview HTML or Telegram payloads."""
from __future__ import annotations

import io
import math
import multiprocessing
import time

MB = 1024 * 1024
MAX_FILE = 12 * MB
MAX_PAGES = 16
FORMATS = {'image/jpeg':'JPEG', 'image/png':'PNG', 'image/webp':'WEBP', 'application/pdf':'PDF'}


def jpeg(im, side, quality):
    from PIL import Image
    im.thumbnail((side, side), Image.Resampling.LANCZOS)
    # Fresh pixels, no source metadata, profile, file name or animation.
    clean = Image.new("RGB", im.size, "white")
    if 'A' in im.getbands() or 'transparency' in im.info:
        layer = im.convert("RGBA")
        clean.paste(layer, mask=layer.getchannel("A"))
    else:
        clean.paste(im.convert('RGB'))
    buf = io.BytesIO()
    clean.save(buf, format='JPEG', quality=quality)
    return buf.getvalue(), clean


def decode(raw, mime):
    from PIL import Image, ImageOps
    if not 0 < len(raw) <= MAX_FILE:
        raise ValueError()
    if mime != 'application/pdf':
        with Image.open(io.BytesIO(raw), formats=[FORMATS[mime]]) as im:
            if (im.format != FORMATS[mime] or im.width * im.height > 25_000_000
                    or max(im.size) > 16000 or getattr(im, 'n_frames', 1) != 1):
                raise ValueError()
            im.verify()
        with Image.open(io.BytesIO(raw), formats=[FORMATS[mime]]) as im:
            im.load()
            full, image = jpeg(ImageOps.exif_transpose(im), 2200, 90)
            return [jpeg(image, 480, 83)[0], full]
    import pypdfium2 as pdfium
    if not raw.startswith(b'%PDF-') or not raw.rstrip().endswith(b'%%EOF'):
        raise ValueError()
    pages, previews = [], []
    # PDFium runs in one dedicated short-lived process. No form environment or JS.
    doc = pdfium.PdfDocument(raw)
    try:
        if not 1 <= len(doc) <= MAX_PAGES:
            raise ValueError()
        for i in range(len(doc)):
            page = doc[i]
            w, h = page.get_size()
            if not all(math.isfinite(x) and 1 <= x <= 30000 for x in (w,h)) or max(w,h)>24*min(w,h):
                raise ValueError()
            bitmap = page.render(scale=1500/max(w,h), draw_annots=False)
            try:
                view, image = jpeg(bitmap.to_pil(), 1500, 88)
                pages.append(image)
                previews.append(view)
            finally:
                bitmap.close()
                page.close()
            if sum(map(len,previews)) > MAX_FILE:
                raise ValueError()
    finally:
        doc.close()
    # Rebuild from pixels so links, scripts, attachments and metadata cannot be sent.
    output = io.BytesIO()
    pages[0].save(output,format='PDF',save_all=True,append_images=pages[1:],resolution=144,quality=88)
    if output.tell() > MAX_FILE:
        raise ValueError()
    return [jpeg(pages[0],480,83)[0],output.getvalue(),*previews]


def _worker(channel, raw, mime):
    try:
        bufs = decode(raw,mime)
        channel.send_bytes(bytes([len(bufs)]))
        for b in bufs:
            channel.send_bytes(b)
    except Exception:
        channel.send_bytes(b"\x00")
    finally:
        channel.close()


def render(raw, mime):
    # No pickle is read from the decoder. A corrupt file must not crash the service.
    ctx = multiprocessing.get_context('spawn')
    read, write = ctx.Pipe(False)
    job = ctx.Process(target=_worker, args=(write,raw,mime),daemon=True)
    deadline=time.monotonic()+35
    try:
        job.start()
        write.close()
        if not read.poll(max(0,deadline-time.monotonic())):
            raise ValueError()
        count=read.recv_bytes(1)[0]
        if not (3 <= count <= MAX_PAGES+2 if mime=='application/pdf' else count==2):
            raise ValueError()
        data=[]
        for i in range(count):
            if not read.poll(max(0,deadline-time.monotonic())):
                raise ValueError()
            block=read.recv_bytes(MAX_FILE)
            if not block.startswith(b'%PDF-' if i==1 and mime=='application/pdf' else b'\xff\xd8'):
                raise ValueError()
            data.append(block)
        return data
    finally:
        read.close()
        write.close()
        if job.pid:
            job.join(.25)
            if job.is_alive():
                job.kill()
                job.join()
            job.close()

