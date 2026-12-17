"""Leitura de arquivos dentro de um ZIP remoto, baixando só as faixas necessárias.

Os microdados do Inep têm centenas de MB. Para ler um arquivo pequeno de dentro
deles (por exemplo, a tabela de itens), `zipfile` precisa de acesso aleatório; o
`RangeFile` traduz isso em requisições HTTP com cabeçalho Range. Uso apenas na
montagem do banco, nunca no app em execução (que é offline).
"""
from __future__ import annotations

import io
import urllib.request
from typing import Callable

USER_AGENT = "tutor-enem/0.1 (projeto educacional)"


class RangeFile(io.RawIOBase):
    """Arquivo somente leitura, com cache por blocos, sobre uma função `fetch(início, fim)`.

    `fetch` devolve os bytes de [início, fim], com fim inclusivo (como no HTTP).
    """

    def __init__(self, size: int, fetch: Callable[[int, int], bytes], block: int = 1 << 20):
        self._size, self._fetch, self._block = size, fetch, block
        self._pos = 0
        self._cache: dict[int, bytes] = {}
        self.bytes_fetched = 0

    # --- interface de arquivo ---
    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self._size}[whence]
        self._pos = max(0, min(self._size, base + offset))
        return self._pos

    def _block_bytes(self, index: int) -> bytes:
        if index not in self._cache:
            start = index * self._block
            end = min(self._size, start + self._block) - 1
            data = self._fetch(start, end)
            self.bytes_fetched += len(data)
            self._cache[index] = data
        return self._cache[index]

    def read(self, size: int = -1) -> bytes:
        if self._pos >= self._size:
            return b""
        end = self._size if size is None or size < 0 else min(self._size, self._pos + size)
        out = bytearray()
        pos = self._pos
        while pos < end:
            index, offset = divmod(pos, self._block)
            chunk = self._block_bytes(index)[offset : offset + (end - pos)]
            if not chunk:
                break
            out += chunk
            pos += len(chunk)
        self._pos = pos
        return bytes(out)

    def readinto(self, b) -> int:
        data = self.read(len(b))
        b[: len(data)] = data
        return len(data)


def open_remote(url: str, block: int = 1 << 20) -> RangeFile:
    """Abre uma URL que aceite Range (HTTP 206). Falha se o servidor não aceitar."""
    head = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(head, timeout=60) as r:
        size = int(r.headers["Content-Length"])
        if r.headers.get("Accept-Ranges", "").lower() != "bytes":
            raise RuntimeError("o servidor não informa suporte a Range; baixe o arquivo inteiro")

    def fetch(start: int, end: int) -> bytes:
        req = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Range": f"bytes={start}-{end}"}
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            if resp.status != 206:
                raise RuntimeError(f"esperado HTTP 206, veio {resp.status}")
            return resp.read()

    return RangeFile(size=size, fetch=fetch, block=block)
