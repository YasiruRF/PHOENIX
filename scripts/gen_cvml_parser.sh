#!/usr/bin/env bash
# Regenerate the CVML parser. Needs Java and the ANTLR 4.13.2 complete jar (version must match the
# antlr4-python3-runtime pin in pyproject.toml). The generated files are committed, so Java is only
# needed when the grammar changes.
#   ANTLR_JAR=/path/to/antlr4-4.13.2-complete.jar scripts/gen_cvml_parser.sh
set -euo pipefail
: "${ANTLR_JAR:?set ANTLR_JAR to antlr4-4.13.2-complete.jar (https://repo1.maven.org/maven2/org/antlr/antlr4/4.13.2/)}"
cd "$(dirname "$0")/../src/phoenix/cvml"
java -jar "$ANTLR_JAR" -Dlanguage=Python3 -visitor -no-listener -o _gen grammar/CVML.g4
mv _gen/grammar/*.py _gen/ 2>/dev/null || true
rm -rf _gen/grammar _gen/*.interp _gen/*.tokens
touch _gen/__init__.py
