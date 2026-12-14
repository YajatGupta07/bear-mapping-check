"""Hand classification (2026-12-15) of sample2 packages verify.py did not find in their linked repo,
using notfound_search.json (GitHub code search) plus registry checks. Run: python3 sample2/notfound_classes.py"""
import collections
import json
import os

CLASSES = {
    "built or generated from the repo (name made by build tooling)": [
        "stm32f7", "odoo-addon-mis-builder-total-committed-purchase", "odoo-addon-product-uom-reference",
        "odoo12-addon-attribute-set", "odoo12-addon-base-tier-validation", "odoo13-addon-stock-picking-invoice-link",
        "odoo14-addon-l10n-ro-account-bank-statement-import-mt940-base", "odoo14-addon-survey-description",
        "types-jsonschema", "types-psutil", "opencv-contrib-python", "opencv-python-headless", "pycryptodomex",
        "boto3-dataclass-cloudhsm", "botocore-a-la-carte-batch", "@tsconfig/esm", "conditional-type-checks",
        "@types/hyper-function-component", "robotpy-hal", "@stdlib/assert-is-ndarray-like"],
    "in a monorepo or file the checker did not reach (name found by code search)": [
        "aws-credential-types", "stak-time", "vercel_runtime", "@ckeditor/ckeditor5-ckbox", "@vue/devtools",
        "postcss-reduce-transforms", "googleapis-common-protos", "hull-core", "hepyy-fastjet", "decimal.js",
        "fastpriorityqueue"],
    "old, removed or deprecated name (code no longer in the repo)": [
        "babel-cli", "babel-plugin-external-helpers", "babel-plugin-transform-es2015-modules-commonjs",
        "babel-preset-es2015", "babel-runtime", "@babel/plugin-syntax-dynamic-import", "@react-native/normalize-color",
        "aws-smithy-http-tower", "failure_derive", "neo4j-driver", "gcloud", "@bentley/imodeljs-i18n", "jQuery",
        "asyncio", "crypto"],
    "republished by another account, keeping the original repo link": [
        "@dulcetjs/webpack", "clone-agave-reserved-account-keys", "unrest_tmp_synom",
        "@monotykamary/cordis-plugin-include", "@trivikr-test/fetch-http-handler-esm-wrapper",
        "@trivikr-test/service-client-documentation-generator-esm-wrapper", "hubot-mock-adapter-v3"],
    "spam-like (no real source)": ["aid-guard1", "branch-body-web3-feel", "lynxfaktor", "shortamo"],
    "unexplained": ["chio-fincred", "@uidu/build-utils", "alibabacloud-oss-sdk-py2", "atomli", "bdist_mpkg",
                    "deepcopyall", "pyqtads"],
}

here = os.path.dirname(os.path.abspath(__file__))
found = json.load(open(os.path.join(here, "notfound_search.json")))
names = {k.split("|")[1] for k in found}
by_name = {n: c for c, ns in CLASSES.items() for n in ns}
assert names == set(by_name), (names - set(by_name), set(by_name) - names)
count = collections.Counter(by_name[k.split("|")[1]] for k in found)
for c in CLASSES:
    print(f"{count[c]:3d}  {c}")
print(f"{sum(count.values()):3d}  total")
