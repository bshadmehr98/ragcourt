"""tiktoken's encoding files: whether one is on this machine, and the yes before it is fetched (change 0007).

tiktoken reads an encoding from its own cache and otherwise fetches it from openaipublic.blob.core.windows.net
the first time it is used. ``langchain.token`` would do that before the plan is shown, so, as with an
in-process model, a missing file is listed in the plan and fetched only after the user's yes.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from ragcourt.errors import ConfigError

ENCODING_HOST = "openaipublic.blob.core.windows.net"
# The files of the encodings tiktoken ships (its openai_public registry); others are not known here.
ENCODING_FILES = {
    "cl100k_base": f"https://{ENCODING_HOST}/encodings/cl100k_base.tiktoken",
    "o200k_base": f"https://{ENCODING_HOST}/encodings/o200k_base.tiktoken",
    "p50k_base": f"https://{ENCODING_HOST}/encodings/p50k_base.tiktoken",
    "r50k_base": f"https://{ENCODING_HOST}/encodings/r50k_base.tiktoken",
}


def tiktoken_cache() -> Path:
    """Where tiktoken keeps encoding files (its environment variables first)."""
    for variable in ("TIKTOKEN_CACHE_DIR", "DATA_GYM_CACHE_DIR"):
        if os.environ.get(variable):
            return Path(os.environ[variable])
    return Path(tempfile.gettempdir()) / "data-gym-cache"


def encoding_on_machine(encoding: str) -> bool:
    """True when tiktoken has the encoding's file in its cache (named by the SHA-1 of its address)."""
    address = ENCODING_FILES.get(encoding)
    if address is None:
        return False
    return (tiktoken_cache() / hashlib.sha1(address.encode()).hexdigest()).is_file()  # noqa: S324 (tiktoken's own file name)


def check_encoding(encoding: str, *, allow_download: bool) -> None:
    """Refuse to let tiktoken fetch an encoding file without the user's yes."""
    if not allow_download and not encoding_on_machine(encoding):
        raise ConfigError(
            f"tiktoken's {encoding} file is not on this machine, and ragcourt lets it be fetched from "
            f"{ENCODING_HOST} only after you agree: run `ragcourt rank` and answer yes when the plan asks."
        )
