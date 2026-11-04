"""Validate the workbook inside tableau/ma-sports-betting.twbx against Tableau's official TWB schema.

    python3 validate_twb.py /path/to/tableau-document-schemas/schemas/2026_1/twb_2026.1.0.xsd

The schema lives at https://github.com/tableau/tableau-document-schemas and is not
committed here. Passing means the XML is structurally valid; it does not prove the
workbook opens in Tableau (Tableau calls that semantic validation).
"""
import sys
import zipfile
from pathlib import Path
from lxml import etree

HERE = Path(__file__).resolve().parent
# The published XSD imports the "user" and "xml" namespaces without a schema location.
# Supply small stand ins: Tableau's user:* attributes are free form, xml:base is standard.
USER_XSD = b"""<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
  targetNamespace="http://www.tableausoftware.com/xml/user">
  <xs:attributeGroup name="UserAttributes-AG"><xs:anyAttribute processContents="skip"/></xs:attributeGroup>
</xs:schema>"""
XML_XSD = b"""<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
  targetNamespace="http://www.w3.org/XML/1998/namespace">
  <xs:attribute name="base" type="xs:anyURI"/>
</xs:schema>"""


class Stubs(etree.Resolver):
    def resolve(self, url, pubid, context):
        if url.endswith("user.xsd"):
            return self.resolve_string(USER_XSD, context)
        if url.endswith("xml.xsd"):
            return self.resolve_string(XML_XSD, context)
        return None


text = Path(sys.argv[1]).read_text(encoding="utf-8")
text = text.replace('<xs:import namespace="http://www.tableausoftware.com/xml/user"/>',
                    '<xs:import namespace="http://www.tableausoftware.com/xml/user" schemaLocation="user.xsd"/>')
text = text.replace('<xs:import namespace="http://www.w3.org/XML/1998/namespace"/>',
                    '<xs:import namespace="http://www.w3.org/XML/1998/namespace" schemaLocation="xml.xsd"/>')
parser = etree.XMLParser()
parser.resolvers.add(Stubs())
schema = etree.XMLSchema(etree.fromstring(text.encode("utf-8"), parser, base_url="stub/"))
with zipfile.ZipFile(HERE / "tableau/ma-sports-betting.twbx") as z:
    doc = etree.fromstring(z.read("ma-sports-betting.twb")).getroottree()
if schema.validate(doc):
    print("ma-sports-betting.twb is valid against", Path(sys.argv[1]).name)
else:
    for e in schema.error_log:
        print(f"line {e.line}: {e.message}")
    sys.exit(1)
