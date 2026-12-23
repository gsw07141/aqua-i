"""팀 열람용 노트북을 별도 커널에서 처음부터 실행한다."""

import os

import nbformat as nb
from nbclient import NotebookClient

from utils import ROOT, log


def execute():
    for name, path in [
        ("IPYTHONDIR", "ipython"),
        ("JUPYTER_RUNTIME_DIR", "runtime"),
        ("JUPYTER_CONFIG_DIR", "jupyter"),
    ]:
        os.environ[name] = str(ROOT / ".cache" / path)
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        book = nb.read(path, 4)
        client = NotebookClient(
            book, timeout=120, kernel_name="python3", allow_errors=False, record_timing=False
        )
        client.execute(cwd=str(path.parent))
        for cell in book.cells:
            if cell.cell_type == "code":
                assert cell.execution_count and all(x.output_type != "error" for x in cell.outputs)
        nb.validate(book)
        nb.write(book, path)
        log("%s 실행 성공, 코드 셀 %d", path.name, sum(c.cell_type == "code" for c in book.cells))


if __name__ == "__main__":
    execute()
