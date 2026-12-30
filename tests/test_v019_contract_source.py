"""Static-only checks: not a replacement for solc compilation or a security audit."""
from pathlib import Path

CODE=(Path(__file__).resolve().parent.parent/'contracts'/'SecureVPPGridScheduler.sol').read_text()


def test_status_and_authority_separation_declared():
    assert 'enum RequestStatus { Submitted, Approved, KeyPublished, Executed, Rejected, Cancelled }' in CODE
    assert all(('function '+f+'(') in CODE for f in
               ('registerUser','updateUserMetadata','changeUserRole','setUserActive','cancelRequest','revokeDelegation'))
    assert 'require(users[account].role == Role.None, "account already registered")' in CODE
    assert CODE.count('_requireLiveParticipants(r);') == 3


def test_no_balances_or_plaintext_in_storage_struct():
    block=CODE.split('struct SchedulingRequest {',1)[1].split('}',1)[0]
    assert 'cipherTextRef' in block and 'reKeyRef' in block
    assert 'plaintext' not in block.lower()


def test_solidity_brace_balance_outside_comments():
    import re
    cleaned=re.sub(r'/\*.*?\*/|//[^\n]*','',CODE,flags=re.S)
    assert cleaned.count('{') == cleaned.count('}')
