from junitparser import TestSuite


def test_remove_nested_case_refreshes_parent_counts():
    suite = TestSuite.fromstring(
        '<testsuite name="top"><testcase name="keep"/>'
        '<testsuite name="inner"><testsuite name="leaf">'
        '<testcase name="remove"><failure/></testcase>'
        "</testsuite></testsuite></testsuite>"
    )
    inner = next(suite.testsuites())
    leaf = next(inner.testsuites())
    assert (suite.tests, inner.tests, leaf.tests) == (2, 1, 1)
    suite.remove_testcase(list(suite)[1])
    assert [case.name for case in suite] == ["keep"]
    assert (suite.tests, inner.tests, leaf.tests) == (1, 0, 0)
    assert (suite.failures, inner.failures, leaf.failures) == (0, 0, 0)
