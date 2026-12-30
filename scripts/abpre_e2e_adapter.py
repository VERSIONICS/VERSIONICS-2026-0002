"""Optional cryptography-provider smoke-test interface, NOT a CP-ABE/PRE implementation.

Real end-to-end security verification needs an independently vetted,
protocol-compatible backend. This module only specifies the interoperability
contract and a positive/negative functional sequence. It never substitutes a
toy cipher or asserts that a mock proves cryptographic security.
"""
from __future__ import annotations
from typing import Protocol

class ABPREBackend(Protocol):
    name: str
    independently_audited: bool
    def encrypt(self, plaintext: bytes, policy: str) -> bytes: ...
    def make_rekey(self, sender_attrs: set, recipient_attrs: set, policy: str) -> bytes: ...
    def transform(self, ciphertext: bytes, rekey: bytes) -> bytes: ...
    def decrypt(self, transformed_ciphertext: bytes, attrs: set) -> bytes: ...


def verify_backend(provider: ABPREBackend, *, require_independently_audited=True) -> dict:
    if require_independently_audited and not provider.independently_audited:
        raise RuntimeError('Backend has not been independently audited; cannot report cryptographic validation')
    message = b'reproducible vpg-abpre-toolkit functional validation'
    policy = 'role:operator'
    source = {'role:operator'}
    recipient = {'role:operator'}
    transformed = provider.transform(provider.encrypt(message, policy),
                                     provider.make_rekey(source, recipient, policy))
    if provider.decrypt(transformed, recipient) != message:
        raise AssertionError('authorized plaintext round-trip failed')
    denied = False
    try:
        result = provider.decrypt(transformed, {'role:visitor'})
        denied = result != message
    except (PermissionError, ValueError):
        denied = True
    if not denied:
        raise AssertionError('unauthorized recipient was able to decrypt')
    return {'backend':provider.name,'authorized_roundtrip':True,'unauthorized_blocked':True,
            'cryptographic_security_proven':False}
