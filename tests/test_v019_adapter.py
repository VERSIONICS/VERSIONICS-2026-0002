from dataclasses import dataclass
import pytest
from scripts.abpre_e2e_adapter import verify_backend

class FunctionalMockNotCryptography:
    name='test-only plaintext wrapper'
    independently_audited=False
    def encrypt(self,plaintext,policy):return (policy+'|').encode()+plaintext
    def make_rekey(self,sender_attrs,recipient_attrs,policy):return policy.encode()
    def transform(self,ciphertext,rekey):return ciphertext
    def decrypt(self,blob,attrs):
        policy,msg=blob.split(b'|',1)
        if policy.decode() not in attrs:raise PermissionError('denied')
        return msg


def test_mock_cannot_be_passed_off_as_security_validation():
    with pytest.raises(RuntimeError):
        verify_backend(FunctionalMockNotCryptography())
    r=verify_backend(FunctionalMockNotCryptography(), require_independently_audited=False)
    assert r['authorized_roundtrip'] and r['unauthorized_blocked']
    assert not r['cryptographic_security_proven']
