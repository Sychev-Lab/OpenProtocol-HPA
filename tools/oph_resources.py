"""Bounded resource decoding; the digest checks integrity, not identity or trust."""
import hashlib
import re
import zlib

LIMIT = 32 * 1024

def decode_resource(data, encoding, digest):
    if not data or len(data) > LIMIT or not re.fullmatch('[0-9a-f]{64}', digest or ''):
        raise ValueError('invalid resource size or SHA-256')
    if encoding == 'identity':
        raw = data
    elif encoding == 'gzip':
        decoder = zlib.decompressobj(31)
        try:
            raw = decoder.decompress(data, LIMIT + 1)
        except zlib.error as error:
            raise ValueError("invalid gzip stream") from error
        if len(raw) > LIMIT or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError('invalid, oversized or trailing gzip stream')
    else:
        raise ValueError('unsupported encoding')
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('SHA-256 mismatch')
    return raw
