"""Testes do leitor de ZIP por faixas de bytes (sem rede: usa um fetch falso)."""
import io
import zipfile

from tutor.ingest.remote_zip import RangeFile


def make_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("DADOS/pequeno.csv", "a;b\n1;2\n")
        z.writestr("DADOS/grande.bin", b"x" * 200_000)
        z.writestr("LEIA-ME.txt", "olá")
    return buf.getvalue()


def test_zipfile_reads_one_member_with_few_bytes():
    data = make_zip()
    calls = []

    def fetch(start: int, end: int) -> bytes:  # end inclusivo, como no HTTP
        calls.append((start, end))
        return data[start : end + 1]

    rf = RangeFile(size=len(data), fetch=fetch, block=4096)
    with zipfile.ZipFile(rf) as z:
        assert sorted(z.namelist()) == ["DADOS/grande.bin", "DADOS/pequeno.csv", "LEIA-ME.txt"]
        assert z.read("DADOS/pequeno.csv") == b"a;b\n1;2\n"
    fetched = sum(e - s + 1 for s, e in calls)
    assert fetched < len(data) * 1.1  # nunca mais que o arquivo todo (blocos de 4 KB sobrepõem pouco)
    assert rf.bytes_fetched == fetched


def test_seek_and_read_semantics():
    data = bytes(range(256)) * 10
    rf = RangeFile(size=len(data), fetch=lambda s, e: data[s : e + 1], block=100)
    rf.seek(-10, 2)
    assert rf.read() == data[-10:]
    rf.seek(5)
    assert rf.read(3) == data[5:8] and rf.tell() == 8
    rf.seek(0, 2)
    assert rf.read(5) == b""
