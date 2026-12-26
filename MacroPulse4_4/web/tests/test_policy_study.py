"""Policy demonstrations never silently take real national samples as regions."""

import json

import pytest

from web.research import handle


def test_policy_prototype_separate_from_real_inputs():
    p = {"view": "research", "policy": "clean"}
    result = handle(None, p)
    assert result["synthetic"] is True and result["schema"] == "mp-policy-demo-1"
    assert result["primary"]["estimate"] == pytest.approx(3)
    assert result["alternative"]["estimate"] == pytest.approx(3)
    assert result["placebo"]["estimate"] == pytest.approx(0)
    assert result["primary"]["se"] == pytest.approx((0.26 / 12) ** 0.5)
    assert json.dumps(result, allow_nan=False)
    for bad in [
        {**p, "country": "USA"},
        {**p, "policy": "real"},
        {**p, "view": "provenance"},
        {**p, "factors": "1"},
    ]:
        with pytest.raises(ValueError):
            handle(None, bad)
