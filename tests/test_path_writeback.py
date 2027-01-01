from io import BytesIO

import pytest

from junitparser import JUnitXml, JUnitXmlError


@pytest.mark.parametrize("pretty", [False, True])
def test_write_back_to_source_path(tmp_path, pretty):
    path = tmp_path / "report.xml"
    path.write_bytes(b"<testsuites/>")
    report = JUnitXml.fromfile(path)
    report.name = "updated"
    report.write(pretty=pretty)
    assert JUnitXml.fromfile(path).name == "updated"


def test_stream_input_still_requires_explicit_destination():
    report = JUnitXml.fromfile(BytesIO(b"<testsuites/>"))
    with pytest.raises(JUnitXmlError, match="Missing file"):
        report.write()
