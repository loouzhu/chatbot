import io
import zipfile
from shutil import which

import olefile
from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool
from unstructured.cleaners.core import clean
from unstructured.documents.elements import PageBreak, Text
from unstructured.partition.doc import partition_doc
from unstructured.partition.docx import partition_docx
from unstructured.partition.pdf import partition_pdf
from unstructured.partition.text import partition_text

from app.core.exceptions import AppException
from app.features.file.schema import FileType, ParsedPage


async def _read_upload(
    file: UploadFile, *, max_size: int, rewind: bool = False
) -> bytes:
    try:
        await file.seek(0)
        content = await file.read(max_size + 1)
        if rewind:
            await file.seek(0)
    except (OSError, ValueError) as exc:
        raise AppException("读取上传文件失败", 500) from exc

    if len(content) > max_size:
        raise AppException(f"文件不能超过{max_size / 1024 / 1024}MB", 400)
    return content


# 获取文件类型
async def get_file_type(file: UploadFile, *, max_size: int) -> FileType:
    content = await _read_upload(file, max_size=max_size, rewind=True)
    try:
        # 判断 pdf
        if content.startswith(b"%PDF-"):
            return FileType.PDF

        if is_docx(content):
            return FileType.DOCX

        if is_doc(content):
            return FileType.DOC

        if is_txt(content):
            return FileType.TXT

        raise AppException("不支持的文件类型", 400)

    except UnicodeDecodeError as exc:
        raise AppException("不支持的文本编码", 400) from exc


async def file_parse(
    file: UploadFile, file_type: FileType | str, *, max_size: int
) -> list[ParsedPage]:
    try:
        file_type = FileType(file_type)
    except ValueError as exc:
        raise AppException("不支持的文件类型", 400) from exc
    content = await _read_upload(file, max_size=max_size)
    return await run_in_threadpool(_parse_file, content, file_type)


# 文件内容解析
def _parse_file(content: bytes, file_type: FileType) -> list[ParsedPage]:
    if file_type == FileType.DOC and which("soffice") is None:
        raise AppException("未找到 LibreOffice 转换程序", 500)

    try:
        with io.BytesIO(content) as file:
            match file_type:
                case FileType.PDF:
                    elements = partition_pdf(
                        file=file, strategy="fast", include_page_breaks=True
                    )
                case FileType.DOC:
                    elements = partition_doc(file=file, include_page_breaks=False)
                case FileType.DOCX:
                    elements = partition_docx(file=file, include_page_breaks=False)
                case FileType.TXT:
                    elements = partition_text(file=file, encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise AppException("不支持的文本编码", 400) from exc
    except Exception as exc:
        raise AppException(f"解析 {file_type.value.upper()} 失败", 500) from exc

    if file_type == FileType.PDF and not elements:
        raise AppException("解析 PDF 失败", 500)

    pages: dict[int | None, list[str]] = {}
    pdf_page = 1
    for element in elements:
        if file_type == FileType.PDF and isinstance(element, PageBreak):
            pages.setdefault(pdf_page, [])
            pdf_page += 1
        elif isinstance(element, Text):
            text = clean(element.text, extra_whitespace=True)
            if text:
                pages.setdefault(element.metadata.page_number, []).append(text)

    return [
        ParsedPage(page=page, content="\n".join(texts)) for page, texts in pages.items()
    ]


# 文件类型判断
def is_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            names = z.namelist()
            return "[Content_Types].xml" in names and "word/document.xml" in names
    except (zipfile.BadZipFile, OSError):
        return False


def is_doc(content: bytes) -> bool:
    if not olefile.isOleFile(data=content):
        return False

    try:
        with olefile.OleFileIO(
            io.BytesIO(content), raise_defects=olefile.DEFECT_INCORRECT
        ) as ole:
            if not ole.exists("WordDocument"):
                return False
            with ole.openstream("WordDocument") as word:
                # Word 97–2003 文件信息块以小端序标识 0xA5EC 开头。
                return word.read(2) == b"\xec\xa5"
    except (OSError, ValueError):
        return False


def is_txt(content: bytes) -> bool:
    try:
        content.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False
