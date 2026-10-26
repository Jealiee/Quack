import io
import unittest
from pathlib import Path

from parser.service import extract_explicit_labels, parse_dicom, parse_document, parse_hl7


class HL7ParserTests(unittest.TestCase):
    FIXTURES = Path(__file__).parent / "fixtures" / "hl7"

    def test_realistic_fixture(self):
        message = (self.FIXTURES / "medication_order.hl7").read_text()
        result = parse_hl7(message, "medication_order.hl7")
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "AMOXICILLIN")
        self.assertEqual(fields["dose"]["normalizedValue"], "500 mg")

    def test_malformed_fixture_does_not_raise(self):
        result = parse_hl7((self.FIXTURES / "malformed.hl7").read_text())
        self.assertEqual(result["status"], "needs_review")
        self.assertTrue(any(field["normalizedValue"] is None for field in result["fields"]))

    def test_extracts_supported_segments_with_provenance(self):
        message = "\r".join(
            [
                "MSH|^~\\&|SENDER|FACILITY|QUACK|APP|202610261200||ORM^O01|1|P|2.5",
                "ORC|NW|123",
                "RXO|AMOXICILLIN^Amoxicillin^RXNORM|500|mg|TAB",
                "RXR|PO|Oral",
                "TQ1|1||BID|||10D|202610261200|202610311200",
            ]
        )
        result = parse_hl7(message, "fixture.hl7")
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "AMOXICILLIN")
        self.assertEqual(fields["dose"]["normalizedValue"], "500 mg")
        self.assertEqual(fields["drug"]["source"], "RXO-1")
        self.assertEqual(fields["route"]["normalizedValue"], "PO")
        self.assertEqual(fields["duration"]["normalizedValue"], "10D")
        self.assertEqual(fields["end"]["source"], "TQ1-8")
        self.assertEqual(result["status"], "needs_review")

    def test_rxe_uses_amount_and_units_not_dosage_form(self):
        message = "\r".join(
            [
                "MSH|^~\\&|S|F|R|A|202610261200||RDE^O11|1|P|2.5",
                "RXE|^BID|AMOXICILLIN^Amoxicillin^RXNORM|500|mg|TAB",
            ]
        )
        result = parse_hl7(message)
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["dose"]["normalizedValue"], "500 mg")
        self.assertEqual(fields["dose"]["source"], "RXE-3/RXE-4")

    def test_rxa_uses_administered_amount_and_units(self):
        message = "\r".join(
            [
                "MSH|^~\\&|S|F|R|A|202610261200||RDS^O13|1|P|2.5",
                "RXA|0|1|202610261200|202610261205|CEFTRIAXONE^Ceftriaxone^RXNORM|1|g|",
            ]
        )
        result = parse_hl7(message)
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "CEFTRIAXONE")
        self.assertEqual(fields["dose"]["normalizedValue"], "1 g")

    def test_rxo_dosage_form_is_not_used_as_units(self):
        message = "\r".join(
            [
                "MSH|^~\\&|S|F|R|A|202610261200||ORM^O01|1|P|2.5",
                "RXO|DRUG^Drug|500||TAB",
            ]
        )
        result = parse_hl7(message)
        dose = next(field for field in result["fields"] if field["field"] == "dose")
        self.assertEqual(dose["normalizedValue"], "500")
        self.assertEqual(dose["source"], "RXO-2/RXO-3")

    def test_malformed_message_fails_without_guessing(self):
        result = parse_hl7("this is not an HL7 message")
        self.assertEqual(result["status"], "failed")
        self.assertTrue(all(field["normalizedValue"] is None for field in result["fields"]))

    def test_obx_text_is_not_treated_as_a_dose(self):
        message = "\r".join(
            [
                "MSH|^~\\&|S|F|R|A|1||ORU^R01|1|P|2.5",
                "OBX|1|TX|NOTE||Take with food",
            ]
        )
        result = parse_hl7(message)
        self.assertIn("OBX text was found", " ".join(result["warnings"]))
        dose = next(field for field in result["fields"] if field["field"] == "dose")
        self.assertIsNone(dose["normalizedValue"])

    def test_malformed_dicom_fails_safely(self):
        result = parse_dicom(b"not a DICOM file", "broken.dcm")
        self.assertEqual(result["status"], "failed")
        self.assertTrue(any("DICOM" in warning or "pydicom" in warning for warning in result["warnings"]))

    def test_explicit_dicom_text_labels_are_reviewable(self):
        fields = [
            type("FieldObject", (), {"field": name, "originalValue": None, "normalizedValue": None, "confidence": "unknown", "source": "not found"})()
            for name in ("drug", "dose", "route", "frequency", "duration", "start", "end")
        ]
        extract_explicit_labels("Medication: metformin\nDose: 500 mg\nRoute: oral", "DICOM (0040,0008)", fields)
        values = {field.field: field.normalizedValue for field in fields}
        self.assertEqual(values["drug"], "metformin")
        self.assertEqual(values["dose"], "500 mg")
        self.assertEqual(values["route"], "oral")

    def test_json_medication_fields_are_extracted_with_paths(self):
        result = parse_document('{"medications":[{"medication_name":"metformin","strength":"500 mg","route":"oral","frequency":"BID"}]}', "json", "medications.json")
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "metformin")
        self.assertEqual(fields["dose"]["normalizedValue"], "500 mg")
        self.assertIn("medications[0]", fields["drug"]["source"])

    def test_invalid_json_fails_without_guessing(self):
        result = parse_document("{not json", "json", "broken.json")
        self.assertEqual(result["status"], "failed")
        self.assertTrue(all(field["normalizedValue"] is None for field in result["fields"]))

    def test_text_pdf_is_reviewable(self):
        from pypdf import PdfWriter
        # A blank valid PDF exercises the image/empty-PDF failure path without
        # needing a binary fixture in the repository.
        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.write(buffer)
        result = parse_document(buffer.getvalue(), "pdf", "blank.pdf")
        self.assertEqual(result["sourceFormat"], "pdf")
        self.assertIn("searchable text", " ".join(result["warnings"]))

    def test_docx_paragraphs_and_tables_are_reviewable(self):
        from docx import Document
        document = Document()
        document.add_paragraph("Medication: metformin")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Dose: 500 mg"
        table.cell(0, 1).text = "Route: oral"
        buffer = io.BytesIO()
        document.save(buffer)
        result = parse_document(buffer.getvalue(), "docx", "medications.docx")
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "metformin")
        self.assertEqual(fields["dose"]["normalizedValue"], "500 mg")

    def test_doc_has_a_safe_local_extractor_path(self):
        result = parse_document(b"not a real doc", "doc", "broken.doc")
        self.assertEqual(result["sourceFormat"], "doc")
        self.assertIn("local", " ".join(result["warnings"]).lower())

    @unittest.skipUnless(__import__("importlib").util.find_spec("pydicom"), "pydicom is not installed")
    def test_structured_report_text_is_extracted_with_tag_provenance(self):
        import pydicom
        from pydicom.dataset import FileDataset, FileMetaDataset
        from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid

        meta = FileMetaDataset()
        meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
        meta.MediaStorageSOPInstanceUID = generate_uid()
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        meta.ImplementationClassUID = generate_uid()
        dataset = FileDataset("review.dcm", {}, file_meta=meta, preamble=bytes(128))
        dataset.is_little_endian = True
        dataset.is_implicit_VR = False
        item = pydicom.Dataset()
        item.add_new((0x0008, 0x0104), "LO", "Medication: metformin\nDose: 500 mg\nRoute: oral")
        dataset.add_new((0x0040, 0x0008), "SQ", [item])
        buffer = io.BytesIO()
        pydicom.dcmwrite(buffer, dataset)

        result = parse_dicom(buffer.getvalue(), "review.dcm")
        fields = {field["field"]: field for field in result["fields"]}
        self.assertEqual(fields["drug"]["normalizedValue"], "metformin")
        self.assertEqual(fields["drug"]["source"], "DICOM (0008,0104)")


if __name__ == "__main__":
    unittest.main()
