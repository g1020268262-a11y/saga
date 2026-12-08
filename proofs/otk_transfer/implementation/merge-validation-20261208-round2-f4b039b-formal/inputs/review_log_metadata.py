"""Classify a private MongoDB log locally and emit counts without log text or values."""

from collections import Counter
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import sys


SECRET_FIELDS = {
    "password", "passwd", "pwd", "credential", "credentials", "secret", "token",
    "accesstoken", "refreshtoken", "apikey", "authorization", "privatekey", "keyfile",
}
ACCOUNT_FIELDS = {"user", "username", "principal", "userid", "account"}
RECORD_FIELDS = {"document", "documents", "payload", "query", "command", "filter", "record"}
NAMESPACE_FIELDS = {"ns", "namespace", "database", "dbname", "db", "collection"}
ADDRESS_FIELDS = {"ip", "remote", "remoteaddr", "address", "bindip", "localaddr", "host"}
HOST_FIELDS = {"host", "hostname", "machinename"}
ENVIRONMENT_FIELDS = {
    "buildinfo", "operatingsystem", "platform", "architecture", "distribution",
    "version", "targetarch", "distarch", "distmod", "kernelversion",
}
IDENTIFIER_FIELDS = {"pid", "uuid", "connectionid", "clientid", "sessionid", "ident", "port"}
PRIVATE_KEY = re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")
URI_WITH_USERINFO = re.compile(r"mongodb(?:\+srv)?://[^/\s@]+:[^/\s@]+@", re.I)
INLINE_SECRET = re.compile(
    r"\b(?:password|passwd|api[_ -]?key|authorization|access[_ -]?token|client[_ -]?secret)"
    r"\s*[:=]\s*(?!<redacted>|\[redacted\]|null\b|false\b|true\b)[\w./+=-]{4,}",
    re.I,
)
ABSOLUTE_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]|/(?:home|tmp|mnt|var|Users)/)")
IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
GENERIC_VALUES = {"", "-", "none", "null", "<redacted>", "[redacted]", "redacted"}


def has_value(value):
    if isinstance(value, str):
        return value.strip().casefold() not in GENERIC_VALUES
    return bool(value) and not isinstance(value, bool)


def visit(value, findings):
    if isinstance(value, dict):
        for key, leaf in value.items():
            field = re.sub(r"[^a-z]", "", key.casefold())
            if has_value(leaf):
                if field in SECRET_FIELDS:
                    findings.add("potential_secret_field")
                if field in ACCOUNT_FIELDS:
                    findings.add("account_or_principal_field")
                if field in RECORD_FIELDS:
                    findings.add("query_or_record_field")
                if field in NAMESPACE_FIELDS:
                    findings.add("database_or_collection_namespace")
                if field in HOST_FIELDS:
                    findings.add("host_field")
                if field in ADDRESS_FIELDS:
                    findings.add("network_address_field")
                    for candidate in IPV4.findall(str(leaf)):
                        try:
                            address = ipaddress.ip_address(candidate)
                        except ValueError:
                            continue
                        if not (address.is_loopback or address.is_unspecified):
                            findings.add("non_loopback_ipv4_in_address_field")
                if field in ENVIRONMENT_FIELDS:
                    findings.add("os_or_software_metadata")
                if field in IDENTIFIER_FIELDS:
                    findings.add("service_or_runtime_identifier")
            visit(leaf, findings)
    elif isinstance(value, list):
        for item in value:
            visit(item, findings)
    elif isinstance(value, str):
        if PRIVATE_KEY.search(value) or URI_WITH_USERINFO.search(value) or INLINE_SECRET.search(value):
            findings.add("potential_secret_text")
        if ABSOLUTE_PATH.search(value):
            findings.add("absolute_local_path")
        if re.search(r"(?<![\d.])127(?:\.\d{1,3}){3}(?![\d.])|(?<!:)\b(?:localhost|loopback)\b|(?<!:)::1(?![0-9a-f:])",
                     value, re.I):
            findings.add("loopback_reference")
        if re.search(r"\bauth(?:enticat(?:e|ion)|oriz(?:e|ation))\b", value, re.I):
            findings.add("authentication_or_authorization_message")


def inspect(path):
    data = path.read_bytes()
    totals = Counter()
    lines = data.splitlines()
    for line in lines:
        _text = line.decode("utf-8", errors="replace")
        try:
            obj = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            totals["unparsed_lines"] += 1
            obj = _text
        else:
            totals["parsed_json_lines"] += 1
        findings = set()
        visit(obj, findings)
        totals.update(findings)
    for category in ("potential_secret_field", "potential_secret_text", "account_or_principal_field",
                     "query_or_record_field", "host_field", "non_loopback_ipv4_in_address_field",
                     "unparsed_lines"):
        totals.setdefault(category, 0)
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "lines": len(lines),
            "category_counts": dict(sorted(totals.items())),
            "contains_environment_metadata": any(totals[category] for category in
                 ("host_field", "absolute_local_path", "network_address_field", "os_or_software_metadata",
                  "service_or_runtime_identifier", "database_or_collection_namespace")),
            "publication_disposition": "Keep the original local and exclude its raw text from the submission repository. Retain the existing historical manifest and cite it with this hash and review. Provide a separate redacted derivative only if individual log lines are needed."}


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
