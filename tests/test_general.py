import locale
import os
from copy import deepcopy
from unittest import skipIf
from xml.etree import ElementTree as etree

import pytest

from src.junitparser import (
    Attr,
    Element,
    Error,
    Failure,
    FloatAttr,
    IntAttr,
    JUnitXml,
    JUnitXmlError,
    Properties,
    Property,
    Skipped,
    TestCase,
    TestSuite,
)

try:
    from lxml import etree as expected_lxml_etree

    has_lxml = True
except ImportError:
    from xml.etree import ElementTree as expected_xml_etree

    has_lxml = False


class Test_XmlPackage:
    @pytest.mark.skipif(has_lxml, reason="xml package is used unless lxml is installed")
    def test_xml_etree(self):
        from src.junitparser.junitparser import etree as actual_etree

        assert actual_etree == expected_xml_etree

    @pytest.mark.skipif(not has_lxml, reason="lxml package has to be installed")
    def test_lxml_etree(self):
        from src.junitparser.junitparser import etree as actual_etree

        assert actual_etree == expected_lxml_etree


class Test_MergeSuiteCounts:
    def test_merge_test_count(self):
        text1 = """<testsuite name="suitename1" tests="2" failures="1">
        <testcase name="testname1"><failure message="failed"/></testcase>
        <testcase name="testname2"></testcase>
        </testsuite>"""
        test_suite1 = TestSuite.fromstring(text1)

        text2 = """<testsuite name="suitename2" tests="2" skipped="1">
        <testcase name="testname3"><skipped message="no reason given"/></testcase>
        <testcase name="testname4"></testcase>
        </testsuite>"""
        test_suite2 = TestSuite.fromstring(text2)

        combined_suites = JUnitXml()
        combined_suites += test_suite1
        combined_suites += test_suite2
        assert combined_suites.tests == 4
        assert combined_suites.failures == 1
        assert combined_suites.skipped == 1

    def test_merge_same_suite(self):
        text1 = """<testsuite name="suitename1" tests="2" failures="1">
        <testcase name="testname1"><failure message="failed"/></testcase>
        <testcase name="testname2"></testcase>
        </testsuite>"""
        test_suite1 = TestSuite.fromstring(text1)

        text2 = """<testsuite name="suitename1" tests="2" skipped="1">
        <testcase name="testname3"><skipped message="no reason given"/></testcase>
        <testcase name="testname4"></testcase>
        </testsuite>"""
        test_suite2 = TestSuite.fromstring(text2)

        combined_suites = JUnitXml()
        combined_suites += test_suite1
        combined_suites += test_suite2
        suites = list(combined_suites)
        assert len(suites) == 1
        assert combined_suites.tests == 4
        assert combined_suites.failures == 1
        assert combined_suites.skipped == 1


@pytest.fixture()
def locale_fixture():
    old_locale = locale.getlocale(locale.LC_NUMERIC)
    yield
    locale.setlocale(locale.LC_NUMERIC, old_locale)


class Test_Locale:
    @skipIf(os.name == "nt", "Not tested on Windows")
    @pytest.mark.parametrize("loc", ["", "en_US.UTF-8", "de_DE.UTF-8"])
    def test_fromstring_numbers_locale_insensitive(self, loc, locale_fixture):
        "Case relies on that LC_ALL is set in the console."
        locale.setlocale(locale.LC_NUMERIC, loc)
        text = """<testsuites>
        <testsuite errors="0" failures="0" hostname="hooch" name="pytest" skipped="0" tests="2" time="1000.125"
        timestamp="2020-02-05T10:52:33.843536">
        <testcase classname="test_x" file="test_x.py" line="7" name="test_comp_1" time="1,000.025"/>
        <testcase classname="test_x" file="test_x.py" line="10" name="test_comp_2" time="0.1"/>
        </testsuite>
        </testsuites>"""
        result = JUnitXml.fromstring(text)
        suite = next(iter(result))
        assert suite.time == 1000.125
        cases = list(iter(suite))
        assert cases[0].time == 1000.025
        assert cases[1].time == 0.1


class Test_JunitXml:
    def test_fromstring(self):
        text = """<testsuites><testsuite name="suitename1">
        <testcase name="testname1">
        </testcase></testsuite>
        <testsuite name="suitename2">
        <testcase name="testname2">
        </testcase></testsuite></testsuites>"""
        result = JUnitXml.fromstring(text)
        assert isinstance(result, JUnitXml)
        assert len(result) == 2
        assert result.time == 0

    def test_fromstring_no_testsuites(self):
        text = """<testsuite name="suitename1">
        <testcase name="testname1">
        </testcase></testsuite>"""
        result = JUnitXml.fromstring(text)
        assert isinstance(result, JUnitXml)
        assert len(result) == 1
        assert result.time == 0

    def test_fromstring_multiple_fails(self):
        text = """<testsuites>
        <testsuite errors="1" failures="0" hostname="hooch" name="pytest" skipped="1" tests="3" time="0.025"
        timestamp="2020-02-05T10:52:33.843536">
        <testcase classname="test_x" file="test_x.py" line="7" name="test_comp_1" time="0.000"/>
        <testcase classname="test_x" file="test_x.py" line="10" name="test_comp_2" time="0.000">
        <skipped message="unconditional skip" type="pytest.skip">test_x.py:11: unconditional skip</skipped>
        <error message="test teardown failure">
        @pytest.fixture(scope="module") def compb(): yield > raise PermissionError E
        PermissionError test_x.py:6: PermissionError
        </error>
        </testcase>
        </testsuite>
        </testsuites>"""
        result = JUnitXml.fromstring(text)
        assert isinstance(result, JUnitXml)
        assert result.errors == 1
        assert result.skipped == 1
        suite = next(iter(result))
        cases = list(iter(suite))
        assert len(cases[0].result) == 0
        assert len(cases[1].result) == 2
        text = cases[1].result[1].text
        assert "@pytest.fixture" in text

    def test_fromroot_testsuite(self):
        text = """
        <testsuite errors="1" failures="0" hostname="hooch" name="pytest" skipped="1" tests="3" time="0.025"
        timestamp="2020-02-05T10:52:33.843536">
        <testcase classname="test_x" file="test_x.py" line="7" name="test_comp_1" time="0.000"/>
        <testcase classname="test_x" file="test_x.py" line="10" name="test_comp_2" time="0.000">
        <skipped message="unconditional skip" type="pytest.skip">test_x.py:11: unconditional skip</skipped>
        <error message="test teardown failure">
        @pytest.fixture(scope="module") def compb(): yield > raise PermissionError E
        PermissionError test_x.py:6: PermissionError
        </error>
        </testcase>
        </testsuite>"""
        root_elemt = etree.fromstring(text)
        result = JUnitXml.fromroot(root_elemt)
        assert isinstance(result, JUnitXml)
        suites = list(iter(result))
        assert len(suites) == 1
        suite = suites[0]
        assert isinstance(suite, TestSuite)
        assert suite.errors == 1
        assert suite.skipped == 1
        cases = list(iter(suite))
        assert len(cases[0].result) == 0
        assert len(cases[1].result) == 2
        text = cases[1].result[1].text
        assert "@pytest.fixture" in text

    def test_fromroot_testsuites(self):
        text = """<testsuites>
        <testsuite errors="1" failures="0" hostname="hooch" name="pytest" skipped="1" tests="3" time="0.025"
        timestamp="2020-02-05T10:52:33.843536">
        <testcase classname="test_x" file="test_x.py" line="7" name="test_comp_1" time="0.000"/>
        <testcase classname="test_x" file="test_x.py" line="10" name="test_comp_2" time="0.000">
        <skipped message="unconditional skip" type="pytest.skip">test_x.py:11: unconditional skip</skipped>
        <error message="test teardown failure">
        @pytest.fixture(scope="module") def compb(): yield > raise PermissionError E
        PermissionError test_x.py:6: PermissionError
        </error>
        </testcase>
        </testsuite>
        </testsuites>"""
        root_elemt = etree.fromstring(text)
        result = JUnitXml.fromroot(root_elemt)
        assert isinstance(result, JUnitXml)
        assert result.errors == 1
        assert result.skipped == 1
        suite = next(iter(result))
        cases = list(iter(suite))
        assert len(cases[0].result) == 0
        assert len(cases[1].result) == 2
        text = cases[1].result[1].text
        assert "@pytest.fixture" in text

    def test_fromstring_invalid(self):
        text = """<random name="suitename1"></random>"""
        with pytest.raises(Exception) as context:
            JUnitXml.fromstring(text)
        assert isinstance(context.value, JUnitXmlError)

    def test_add_suite(self):
        suite1 = TestSuite("suite1")
        suite2 = TestSuite("suite2")
        result = JUnitXml()
        result.add_testsuite(suite1)
        result.add_testsuite(suite2)
        assert len(result) == 2

    def test_construct_xml(self):
        suite1 = TestSuite()
        suite1.name = "suite1"
        case1 = TestCase()
        case1.name = "case1"
        suite1.add_testcase(case1)
        result = JUnitXml()
        result.add_testsuite(suite1)
        assert result._elem.tag == "testsuites"
        suite = result._elem.findall("testsuite")
        assert len(suite) == 1
        assert suite[0].attrib["name"] == "suite1"
        case = suite[0].findall("testcase")
        assert len(case) == 1
        assert case[0].attrib["name"] == "case1"

    def test_add_testsuite_keeps_live_reference(self):
        # issue 180: add_testsuite used to deepcopy, so cases added afterwards
        # went nowhere
        report = JUnitXml()
        suite = TestSuite("suite")
        report.add_testsuite(suite)
        case1 = TestCase("case 1")
        case1.result = [Failure("message")]
        case2 = TestCase("case 2")
        case2.result = [Failure("message")]
        suite.add_testcase(case1)
        suite.add_testcase(case2)
        report.update_statistics()

        assert len(report) == 1
        attached = next(iter(report))
        assert [case.name for case in attached] == ["case 1", "case 2"]
        assert attached.tests == 2
        assert attached.failures == 2
        assert report.tests == 2
        assert report.failures == 2

    def test_add_testsuite_merge_keeps_live_reference(self):
        # issue 180, this time down the merge branch
        report = JUnitXml()
        suite = TestSuite("suite")
        report.add_testsuite(suite)
        # equal suites get merged, not appended
        other = TestSuite("suite")
        other.add_testcase(TestCase("case 1"))
        report.add_testsuite(other)
        # suite is still the one in the report
        suite.add_testcase(TestCase("case 2"))
        report.update_statistics()

        assert len(report) == 1
        assert [case.name for case in next(iter(report))] == ["case 1", "case 2"]
        assert report.tests == 2

    def test_add_does_not_mutate_operands(self):
        text = """<testsuites>
        <testsuite errors="1" failures="0" hostname="hooch" name="pytest" skipped="1" tests="3" time="0.025"
        timestamp="2020-02-05T10:52:33.843536">
        <testcase classname="test_x" file="test_x.py" line="7" name="test_comp_1" time="0.000"/>
        <testcase classname="test_x" file="test_x.py" line="10" name="test_comp_2" time="0.000">
        <skipped message="unconditional skip" type="pytest.skip">test_x.py:11: unconditional skip</skipped>
        <error message="test teardown failure">
        @pytest.fixture(scope="module") def compb(): yield > raise PermissionError E
        PermissionError test_x.py:6: PermissionError
        </error>
        </testcase>
        </testsuite>
        </testsuites>"""
        a = JUnitXml.fromstring(text)
        b = JUnitXml.fromstring(text)

        result = a + b
        assert a.tests == 2, f"Operand 'a' was mutated! tests={a.tests}"
        assert b.tests == 2, f"Operand 'b' was mutated! tests={b.tests}"
        assert result.tests == 4, f"Result wrong: tests={result.tests}"
        _ = a + b
        assert a.tests == 2, "Operand 'a' emptied after uncaptured +"
        assert b.tests == 2, "Operand 'b' emptied after uncaptured +"

    def test_add(self):
        result1 = JUnitXml()
        suite1 = TestSuite("suite1")
        result1.add_testsuite(suite1)
        result2 = JUnitXml()
        suite2 = TestSuite("suite2")
        result2.add_testsuite(suite2)
        result3 = result1 + result2
        assert len(result3) == 2

    def test_add_same_suite(self):
        result1 = JUnitXml()
        suite1 = TestSuite()
        result1.add_testsuite(suite1)
        result2 = JUnitXml()
        suite2 = TestSuite()
        result2.add_testsuite(suite2)
        result3 = result1 + result2
        assert len(result3) == 1

    def test_iadd(self):
        result1 = JUnitXml()
        suite1 = TestSuite("suite1")
        result1.add_testsuite(suite1)
        result2 = JUnitXml()
        suite2 = TestSuite("suite2")
        result2.add_testsuite(suite2)
        result1 += result2
        assert len(result1) == 2

    def test_iadd_same_suite(self):
        result1 = JUnitXml()
        suite1 = TestSuite()
        result1.add_testsuite(suite1)
        result2 = JUnitXml()
        suite2 = TestSuite()
        result2.add_testsuite(suite2)
        result1 += result2
        assert len(result1) == 1

    def test_add_two_same_suites(self):
        suite1 = TestSuite()
        case1 = TestCase(name="case1")
        suite1.add_testcase(case1)
        suite2 = TestSuite()
        case2 = TestCase(name="case2")
        suite2.add_testcase(case2)
        suite3 = TestSuite()
        suite2.add_testsuite(suite3)
        result = suite1 + suite2
        assert isinstance(result, TestSuite)
        assert len(list(iter(result))) == 2
        assert len(list(iter(result.testsuites()))) == 1

    def test_iadd_two_same_suites(self):
        suite1 = TestSuite()
        case1 = TestCase(name="case1")
        suite1.add_testcase(case1)
        suite2 = TestSuite()
        case2 = TestCase(name="case2")
        suite2.add_testcase(case2)
        suite3 = TestSuite()
        suite2.add_testsuite(suite3)
        suite1 += suite2
        assert isinstance(suite1, TestSuite)
        assert len(list(iter(suite1))) == 2
        assert len(list(iter(suite1.testsuites()))) == 1

    @pytest.mark.parametrize("in_place", [False, True])
    def test_merge_counts_nested_cases_once(self, in_place):
        left = TestSuite.fromstring(
            '<testsuite name="suite"><testcase name="a" time="1"/></testsuite>'
        )
        right = TestSuite.fromstring(
            """<testsuite name="suite">
                <testcase name="b" time="2"/>
                <testsuite name="child">
                    <testcase name="c" time="4"><failure/></testcase>
                </testsuite>
            </testsuite>"""
        )

        if in_place:
            left += right
            merged = left
        else:
            merged = left + right

        assert (merged.tests, merged.failures, merged.time) == (3, 1, 7)
        assert [case.name for case in merged.iterchildren(TestCase)] == ["a", "b"]
        (child,) = merged.testsuites()
        assert [case.name for case in child] == ["c"]

    def test_add_two_different_suites(self):
        suite1 = TestSuite(name="suite1")
        case1 = TestCase(name="case1")
        suite1.add_testcase(case1)
        suite2 = TestSuite(name="suite2")
        case2 = TestCase(name="case2")
        suite2.add_testcase(case2)
        result = suite1 + suite2
        assert isinstance(result, JUnitXml)
        assert len(list(iter(result))) == 2

    def test_iadd_two_different_suites(self):
        suite1 = TestSuite(name="suite1")
        case1 = TestCase(name="case1")
        suite1.add_testcase(case1)
        suite2 = TestSuite(name="suite2")
        case2 = TestCase(name="case2")
        suite2.add_testcase(case2)
        suite1 += suite2
        assert isinstance(suite1, JUnitXml)
        assert len(list(iter(suite1))) == 2

    def _xml_with_stats(self, name, passes, failures):
        # one suite, counts already written out
        xml = JUnitXml()
        suite = TestSuite(name)
        for i in range(passes):
            suite.add_testcase(TestCase(f"{name}_pass{i}"))
        for i in range(failures):
            case = TestCase(f"{name}_fail{i}")
            case.result = [Failure("boom")]
            suite.add_testcase(case)
        xml.add_testsuite(suite)
        xml.update_statistics()
        return xml

    def test_iadd_refreshes_stale_statistics(self):
        # issue 177: IntAttr only counts when the attr is missing, so += has to
        # refresh it by hand
        a = self._xml_with_stats("A", 5, 2)
        b = self._xml_with_stats("B", 3, 1)
        assert (a.tests, a.failures) == (7, 2)

        a += b

        assert a.tests == 11
        assert a.failures == 3
        assert sum(1 for suite in a for _ in suite) == 11

    def test_iadd_self_merge_refreshes_statistics(self):
        # issue 177, x += x
        xml = self._xml_with_stats("A", 4, 0)
        xml += xml
        assert sum(1 for suite in xml for _ in suite) == 8
        assert xml.tests == 8

    def test_add_and_iadd_agree(self):
        # issue 177: + and += must give the same thing
        added = self._xml_with_stats("A", 5, 2) + self._xml_with_stats("B", 3, 1)
        inplace = self._xml_with_stats("A", 5, 2)
        inplace += self._xml_with_stats("B", 3, 1)

        assert (added.tests, added.failures) == (inplace.tests, inplace.failures)
        assert len(added) == len(inplace)
        assert [suite.name for suite in added] == [suite.name for suite in inplace]

    def test_add_bare_testsuite_matches_iadd(self):
        # += takes a bare testsuite, + used to iterate it as if it were a
        # testsuites and drop the cases under the root
        suite = TestSuite("B")
        suite.add_testcase(TestCase("b0"))
        suite.add_testcase(TestCase("b1"))

        added = self._xml_with_stats("A", 1, 0) + suite
        inplace = self._xml_with_stats("A", 1, 0)
        inplace += deepcopy(suite)

        assert len(added) == 2
        assert added.tests == 3
        assert (added.tests, len(added)) == (inplace.tests, len(inplace))
        # no testcase directly under testsuites
        assert added._elem.find("testcase") is None

    def test_add_iterable_of_suites(self):
        # + never looked at the operand's element, so a plain list works.
        # += takes one now too.
        suites = [TestSuite("B"), TestSuite("C")]
        for i, suite in enumerate(suites):
            suite.add_testcase(TestCase(f"case{i}"))

        added = self._xml_with_stats("A", 2, 0) + suites
        inplace = self._xml_with_stats("A", 2, 0)
        inplace += deepcopy(suites)

        assert len(added) == 3
        assert added.tests == 4
        assert (len(added), added.tests) == (len(inplace), inplace.tests)

    def test_add_generator_of_suites(self):
        # NOTE: single pass, don't iterate the operand twice
        suite = TestSuite("B")
        suite.add_testcase(TestCase("b0"))
        result = self._xml_with_stats("A", 2, 0) + (s for s in [suite])
        assert len(result) == 2
        assert result.tests == 3

    def test_xml_statistics(self):
        result1 = JUnitXml()
        suite1 = TestSuite()
        result1.add_testsuite(suite1)
        result2 = JUnitXml()
        suite2 = TestSuite()
        result2.add_testsuite(suite2)
        result3 = result1 + result2
        result3.update_statistics()
        assert result3.tests == 0


class Test_TestSuite:
    def test_fromstring(self):
        text = """<testsuite name="suitename" time="1.32">
        <testcase name="testname">
        <failure message="failure message" type="FailureType"/>
        </testcase></testsuite>"""
        suite = TestSuite.fromstring(text)
        assert suite.time == 1.32
        suite.update_statistics()
        assert suite.name == "suitename"
        assert suite.tests == 1

    def test_props_fromstring(self):
        text = """<testsuite name="suitename">
        <properties><property name="name1" value="value1"/></properties>
        </testsuite>"""
        suite = TestSuite.fromstring(text)
        for prop in suite.properties():
            assert prop.name == "name1"
            assert prop.value == "value1"

    def test_quoted_attr(self):
        text = """<testsuite name="suitename with &quot;quotes&quot;">
        </testsuite>"""
        suite = TestSuite.fromstring(text)
        assert suite.name == 'suitename with "quotes"'

    def test_combining_testsuite_should_keep_name(self):
        text1 = """<testsuite name="suitename1" tests="2" failures="1">
        <testcase name="testname1"><failure message="failed"/></testcase>
        <testcase name="testname2"></testcase>
        </testsuite>"""
        test_suite1 = TestSuite.fromstring(text1)

        text2 = """<testsuite name="suitename2" tests="2" skipped="1">
        <testcase name="testname3"><skipped message="no reason given"/></testcase>
        <testcase name="testname4"></testcase>
        </testsuite>"""
        test_suite2 = TestSuite.fromstring(text2)

        combined_suites = JUnitXml()
        combined_suites += test_suite1
        combined_suites += test_suite2

        assert [s.name for s in combined_suites] == ["suitename1", "suitename2"]

    def test_len(self):
        text = """<testsuite name="suitename"><testcase name="testname"/>
        <testcase name="testname2"/>
        </testsuite>"""
        suite = TestSuite.fromstring(text)
        assert len(suite) == 2

    def test_add_case(self):
        suite = TestSuite()
        assert suite.tests == 0
        case1 = TestCase()
        case2 = TestCase()
        case2.result = [Failure()]
        case3 = TestCase()
        case3.result = [Error()]
        case4 = TestCase()
        case4.result = [Skipped()]
        suite.add_testcase(case1)
        suite.add_testcase(case2)
        suite.add_testcase(case3)
        suite.add_testcase(case4)
        suite.update_statistics()
        assert suite.tests == 4
        assert suite.failures == 1
        assert suite.errors == 1
        assert suite.skipped == 1

    def test_case_count(self):
        suite = TestSuite()
        case1 = TestCase()
        suite.add_testcase(case1)
        assert suite.tests == 1
        assert suite.failures == 0

    def test_add_property(self):
        suite = TestSuite()
        suite.add_property("name1", "value1")
        res_prop = next(suite.properties())
        assert res_prop.name == "name1"
        assert res_prop.value == "value1"

    def test_remove_case(self):
        suite = TestSuite()
        case1 = TestCase()
        case1.name = "test1"
        case2 = TestCase()
        case2.name = "test2"
        suite.add_testcase(case1)
        suite.add_testcase(case2)
        suite.remove_testcase(case1)
        assert len(suite) == 1

    def test_remove_property(self):
        suite = TestSuite()
        suite.add_property("name1", "value1")
        suite.add_property("name2", "value2")
        suite.add_property("name3", "value3")
        for prop in suite.properties():
            if prop.name == "name2":
                suite.remove_property(prop)
        assert len(list(suite.properties())) == 2

    def test_remove_property_from_none(self):
        suite = TestSuite()
        suite.remove_property(Property("key", "value"))
        # Nothing should happen

    def test_suite_in_suite(self):
        suite = TestSuite("parent")
        childsuite = TestSuite("child")
        suite.add_testsuite(childsuite)
        assert len(list(suite.testsuites())) == 1

    def test_case_time(self):
        suite = TestSuite()
        case1 = TestCase()
        case1.name = "test1"
        case1.time = 15
        suite.add_testcase(case1)
        suite.update_statistics()
        assert suite.time == 15

    def test_wrong_attr_type(self):
        suite = TestSuite()
        with pytest.raises(TypeError):
            suite.time = "abc"
        with pytest.raises(TypeError):
            suite.tests = 10.5

    def test_suite_eq(self):
        suite = TestSuite()
        suite.add_property("name1", "value1")
        suite2 = deepcopy(suite)
        assert suite == suite2

    def test_suite_ne(self):
        suite = TestSuite()
        suite.add_property("name1", "value1")
        suite2 = deepcopy(suite)
        suite2.add_property("name2", "value2")
        assert suite != suite2

    def test_add_cases(self):
        suite = TestSuite()
        assert suite.tests == 0
        case1 = TestCase()
        case2 = TestCase()
        case2.result = [Failure()]
        case3 = TestCase()
        case3.result = [Error()]
        case4 = TestCase()
        case4.result = [Skipped()]
        suite.add_testcases([case1, case2, case3, case4])
        suite.update_statistics()
        assert suite.tests == 4
        assert suite.failures == 1
        assert suite.errors == 1
        assert suite.skipped == 1


class Test_TestCase:
    def test_case_fromstring(self):
        text = """<testcase name="testname">
        <failure message="failure message" type="FailureType"/>
        <system-out>System out</system-out>
        <system-err>System err</system-err>
        </testcase>"""
        case = TestCase.fromstring(text)
        assert case.name == "testname"
        assert isinstance(case.result[0], Failure)
        assert case.system_out == "System out"
        assert case.system_err == "System err"

    def test_xml_multi_results(self):
        text = """<testcase name="testname">
        <failure message="failure message" type="FailureType"/>
        <skipped message="skipped message" type="FailureType"/>
        </testcase>
        """
        case = TestCase.fromstring(text)
        # no assertion raised
        assert case.name == "testname"
        assert len(case.result) == 2

    def test_multi_results(self):
        case = TestCase("testname")
        err = Error("err msg", "err_type")
        fail1 = Failure("fail msg 1", "fail_type")
        fail2 = Failure("fail msg 2", "fail_type")
        fail3 = Failure("fail msg 3", "fail_type")
        fail4 = Failure("fail msg 4", "fail_type")
        case.result += [err]
        assert len(case.result) == 1
        case.result += [fail1]
        assert len(case.result) == 2
        case.result += [fail2]
        assert len(case.result) == 3
        case.result += [fail3]
        assert len(case.result) == 4
        case.result += [fail4]
        assert len(case.result) == 5

    def test_case_attributes(self):
        case = TestCase()
        case.name = "testname"
        case.classname = "testclassname"
        case.time = 15.123
        case.result = [Skipped()]
        case.result[0].text = "woah skipped"
        assert case.name == "testname"
        assert case.classname == "testclassname"
        assert case.time == 15.123
        assert isinstance(case.result[0], Skipped)
        assert case.result[0].text == "woah skipped"

    def test_case_init_with_attributes(self):
        case = TestCase("testname", "testclassname", 15.123)
        case.result = [Skipped()]
        assert case.name == "testname"
        assert case.classname == "testclassname"
        assert case.time == 15.123
        assert isinstance(case.result[0], Skipped)

    def test_case_output(self):
        case = TestCase()
        case.system_err = "error message"
        case.system_out = "out message"
        assert case.system_err == "error message"
        assert case.system_out == "out message"
        case.system_err = "error2"
        case.system_out = "out2"
        assert case.system_err == "error2"
        assert case.system_out == "out2"

    def test_update_results(self):
        case = TestCase()
        case.result = Skipped()
        assert len(case.result) == 1
        case.result = [Failure(), Skipped()]
        assert len(case.result) == 2

    def test_monkypatch(self):
        TestCase.id = Attr("id")
        case = TestCase()
        case.id = "100"
        assert case.id == "100"

    def test_equal(self):
        case = TestCase()
        case.name = "test1"
        case2 = TestCase()
        case2.name = "test1"
        assert case == case2

    def test_not_equal(self):
        case = TestCase()
        case.name = "test1"
        case2 = TestCase()
        case2.name = "test2"
        assert case != case2

    def test_from_elem(self):
        elem = etree.Element("testcase", name="case1")
        case = TestCase.fromelem(elem)
        assert case.name == "case1"

    def test_from_junit_elem(self):
        case = TestCase()
        case.name = "test1"

        class TestOtherCase(TestCase):
            _tag = "TestOtherCase"
            assertions = Attr()

        other_case = TestOtherCase.fromelem(case)
        assert case.name == other_case.name
        assert other_case.assertions is None
        pytest.raises(AttributeError, lambda: case.assertions)
        other_case.assertions = 20
        assert other_case.assertions == "20"

    def test_to_string(self):
        case = TestCase()
        case.name = "test1"
        case_str = case.tostring()
        assert b"test1" in case_str

    def test_to_nonascii_string(self):
        case = TestCase()
        case.name = "测试1"
        case.result = [Failure("失败", "类型")]
        case_str = case.tostring()
        assert "测试1" in case_str.decode("utf-8")
        assert "失败" in case_str.decode("utf-8")
        assert "类型" in case_str.decode("utf-8")

    def test_system_out(self):
        case = TestCase()
        case.name = "case1"
        assert case.system_out is None
        case.system_out = "output"
        assert case.system_out == "output"

    def test_system_err(self):
        case = TestCase()
        case.name = "case1"
        assert case.system_err is None
        case.system_err = "error"
        assert case.system_err == "error"

    def test_result_eq(self):
        assert Failure("A") == Failure("A")
        assert Skipped("B") != Skipped("A")
        assert Error("C") != Error("B")

    def test_result_attrs(self):
        res1 = Failure("A")
        # NOTE: lxml gives spaceless result
        assert res1.tostring() in [
            b'<failure message="A" />',
            b'<failure message="A"/>',
        ]

    def test_add_child_element(self):
        class CustomElement(Element):
            _tag = "custom"
            foo = Attr()
            bar = Attr()

        testcase = TestCase()
        custom = CustomElement()
        testcase.append(custom)

        assert testcase.tostring() in [
            b"<testcase><custom /></testcase>",
            b"<testcase><custom/></testcase>",
        ]

    def test_case_is_skipped(self):
        case = TestCase()
        case.result = [Skipped()]
        assert case.is_skipped
        assert not case.is_passed
        assert not case.is_failure
        assert not case.is_error

    def test_case_is_passed(self):
        case = TestCase()
        case.result = []
        assert not case.is_skipped
        assert case.is_passed
        assert not case.is_failure
        assert not case.is_error

    def test_case_is_failed(self):
        case = TestCase()
        case.result = [Failure()]
        assert not case.is_skipped
        assert not case.is_passed
        assert case.is_failure
        assert not case.is_error

    def test_case_is_error(self):
        case = TestCase()
        case.result = [Error()]
        assert not case.is_skipped
        assert not case.is_passed
        assert not case.is_failure
        assert case.is_error


class Test_Properties:
    def test_property_repr1(self):
        prop1 = Property("prop1", "1")
        assert prop1.__repr__() == '<Element \'property\' name="prop1" value="1">'

    def test_property_repr2(self):
        prop1 = TestSuite()
        assert prop1.__repr__() == "<Element 'testsuite'>"

    def test_property_eq(self):
        prop1 = Property("prop1", "1")
        prop2 = Property("prop1", "1")
        assert prop1 == prop2

    def test_property_ne(self):
        prop1 = Property("prop1", "1")
        prop2 = Property("prop1", "2")
        assert prop1 != prop2

    def test_properties_eq(self):
        prop1 = Property("prop1", "1")
        prop2 = Property("prop1", "2")
        # Note: an attribute can only be used at one place.
        prop3 = deepcopy(prop1)
        prop4 = deepcopy(prop2)
        props1 = Properties()
        props1.add_property(prop1)
        props1.add_property(prop2)
        props2 = Properties()
        props2.add_property(prop3)
        props2.add_property(prop4)
        assert props1 == props2

    def test_properties_ne(self):
        prop1 = Property("prop1", "1")
        prop2 = Property("prop1", "2")
        prop3 = deepcopy(prop1)
        prop4 = deepcopy(prop1)
        props1 = Properties()
        props1.add_property(prop1)
        props1.add_property(prop2)
        props2 = Properties()
        props2.add_property(prop3)
        props2.add_property(prop4)
        assert props1 != props2

    def test_properties_ne2(self):
        prop1 = Property("prop1", "1")
        prop2 = Property("prop1", "2")
        prop3 = deepcopy(prop1)
        props1 = Properties()
        props1.add_property(prop1)
        props1.add_property(prop2)
        props2 = Properties()
        props2.add_property(prop3)
        assert props1 != props2


class Test_Attrs:
    def test_attr(self):
        TestCase.text = Attr("text")
        TestCase.int = IntAttr("int")
        TestCase.float = FloatAttr("float")
        element = TestCase("foo")
        element.text = "foo"
        element.int = 10
        element.float = 8.5
        assert element.text == "foo"
        assert element.int == 10
        assert element.float == 8.5
