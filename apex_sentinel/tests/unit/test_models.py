import pytest
from pydantic import ValidationError
from apex_sentinel.models.core import Target, Port

def test_target_validation_valid_ip():
    t = Target(ip="192.168.1.1")
    assert t.ip == "192.168.1.1"

def test_target_validation_invalid_ip():
    with pytest.raises(ValidationError):
        Target(ip="999.999.999.999")

def test_target_validation_valid_domain():
    t = Target(domain="example.com")
    assert t.domain == "example.com"

def test_target_validation_invalid_domain():
    with pytest.raises(ValidationError):
        Target(domain="invalid_domain_chars$")

def test_port_validation():
    p = Port(number=80, state="open")
    assert p.number == 80
    
    with pytest.raises(ValidationError):
        Port(number=70000, state="open")
