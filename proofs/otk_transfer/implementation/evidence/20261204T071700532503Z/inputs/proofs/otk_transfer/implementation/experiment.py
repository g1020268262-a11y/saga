"""Source-based OTK-transfer experiments over isolated loopback mTLS.

The client deliberately submits an OTK received by another registered sender.
Provider access, receiver authentication, DH/ACT crypto, token validation,
conversation processing and quota debit use the unmodified implementation.
Only local registration/certificate material and a harmless backend are fixtures.
"""

from __future__ import annotations

import base64
import copy
from contextlib import contextmanager, ExitStack
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import threading
import traceback
from unittest.mock import patch

import bson.json_util
from cryptography import x509
from cryptography.x509.oid import NameOID
import requests
from werkzeug.serving import make_server, WSGIRequestHandler

import saga.config
import saga.common.crypto as sc
from saga.agent import Agent
from saga.ca.CA import CA
from saga.common.contact_policy import match
from saga.local_agent import LocalAgent
from saga.provider.provider import Provider


IDENTITIES = {"A": "receiver@example.com:agent", "B": "senderb@example.com:agent",
              "C": "senderc@example.com:agent"}
FIXTURE_BOUNDARIES = [
    "A fresh loopback MongoDB is supplied by the runner; no existing database is used.",
    "CA downloader factories return a locally generated CA; production CA.verify remains unchanged.",
    "Registration records and cryptographically signed cards/stamps are seeded locally, not registered through HTTP.",
    "Local X.509 fixture certificates use explicit UTC validity and BasicConstraints; certificate-generation and CA-download lifecycle are outside this test.",
    "Provider signing keys/certificate are preloaded; its actual constructor loads them normally.",
    "Endpoint/CA-path configuration is overridden only within the fixture to point to loopback services.",
    "Werkzeug serves the unmodified Provider app over certificate-required TLS; its normal handler extracts the real peer certificate.",
    "A one-connection listener uses Agent.listen-equivalent TLS1.3 settings and calls the unmodified Agent.handle_i_agent_connection.",
    "The initiating client is scripted using production Agent.send/recv, C's own card/certificate/SAC, and production ACT decryption/storage.",
    "The receiver runs unmodified receive_conversation/token_is_valid; CountingBackend replaces only external LLM/tools with a deterministic response.",
    "The client closes after one application response; it does not send TASK_FINISHED, so the ACT remains available for state inspection.",
]


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def raw_public(key) -> bytes:
    return key.public_bytes(sc.serialization.Encoding.Raw, sc.serialization.PublicFormat.Raw)


def raw_private(key) -> bytes:
    return key.private_bytes(sc.serialization.Encoding.Raw, sc.serialization.PrivateFormat.Raw,
                             sc.serialization.NoEncryption())


def pem(cert) -> bytes:
    return cert.public_bytes(sc.serialization.Encoding.PEM)


def fixture_certificate(public_key, name, ca_key, ca_cert=None, is_ca=False):
    """Genuine local registration fixture, with UTC validity for real OpenSSL."""
    subject = x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "SAGA E2 local research"),
                         x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(subject)
               .issuer_name(subject if ca_cert is None else ca_cert.subject)
               .public_key(public_key).serial_number(x509.random_serial_number())
               .not_valid_before(now - timedelta(minutes=5))
               .not_valid_after(now + timedelta(days=1))
               .add_extension(x509.BasicConstraints(ca=is_ca, path_length=None), critical=True)
               .add_extension(x509.SubjectAlternativeName([
                   x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                   critical=False)
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), critical=False))
    if is_ca:
        builder = builder.add_extension(x509.KeyUsage(
            digital_signature=True, content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
            encipher_only=None, decipher_only=None), critical=True)
    else:
        builder = builder.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(
            ca_key.public_key()), critical=False)
    return builder.sign(ca_key, algorithm=None)


class CountingBackend(LocalAgent):
    task_finished_token = "<TASK_FINISHED>"

    def __init__(self, label, recorder):
        self.label = label
        self.recorder = recorder
        self.calls = []

    def run(self, query, initiating_agent=False, agent_instance=None, **kwargs):
        response = "E2_ACK:" + str(query)
        call = {"number": len(self.calls) + 1, "agent": self.label, "query": str(query),
                "initiating_agent": bool(initiating_agent), "response": response}
        self.calls.append(call)
        self.recorder.add("backend_call", **call)
        return self if agent_instance is None else agent_instance, response


def material_for(label, rules, ca, provider, otk_count=1):
    aid = IDENTITIES[label]
    user_sk, user_pk = sc.generate_ed25519_keypair()
    user_cert = fixture_certificate(user_pk, aid.split(":")[0], ca.private_key, ca.cert)
    agent_sk, agent_pk = sc.generate_ed25519_keypair()
    agent_cert = fixture_certificate(agent_pk, aid, ca.private_key, ca.cert)
    sac, pac = sc.generate_x25519_keypair()
    pairs = [sc.generate_x25519_keypair() for _ in range(otk_count)]
    network = {"aid": aid, "device": "e2-loopback", "IP": "127.0.0.1", "port": 12345}
    signed_block = {**network, "pk_a": raw_public(agent_pk), "pac": raw_public(pac),
                    "pk_prov": raw_public(provider.PK_Prov)}
    agent_sig = user_sk.sign(str(signed_block).encode())
    card = {**network, "agent_cert": pem(agent_cert), "pac": raw_public(pac),
            "agent_sig": agent_sig}
    material = {**network, "secret_signing_key": b64(raw_private(agent_sk)),
                "agent_cert": b64(pem(agent_cert)), "pac": b64(raw_public(pac)),
                "sac": b64(raw_private(sac)), "sotks": [b64(raw_private(p[0])) for p in pairs],
                "otks": [b64(raw_public(p[1])) for p in pairs], "contact_rulebook": copy.deepcopy(rules),
                "agent_sig": b64(agent_sig), "stamp": b64(provider.SK_Prov.sign(str(card).encode())),
                "crt_u": b64(pem(user_cert))}
    record = {**card, "one_time_keys": [raw_public(p[1]) for p in pairs],
              "one_time_key_sigs": [user_sk.sign(raw_public(p[1])) for p in pairs],
              "contact_rulebook": copy.deepcopy(rules), "counter": []}
    user = {"uid": aid.split(":")[0], "crt_u": pem(user_cert)}
    return material, record, user


@contextmanager
def fixture(case_name, budget, uri, runtime_dir, recorder, receiver_budget=None):
    runtime_dir = Path(runtime_dir)
    runtime_dir.mkdir(parents=True, exist_ok=True)
    ca = CA.__new__(CA)
    ca.private_key, ca.public_key = sc.generate_ed25519_keypair()
    ca.cert = fixture_certificate(ca.public_key, "saga-e2-local-ca", ca.private_key, is_ca=True)
    ca_path = runtime_dir / "local-ca.crt"
    ca_path.write_bytes(pem(ca.cert))
    provider_path = runtime_dir / "provider"
    provider_path.mkdir()
    provider_sk, provider_pk = sc.generate_ed25519_keypair()
    provider_cert = fixture_certificate(provider_pk, "localhost", ca.private_key, ca.cert)
    sc.save_ed25519_keys(str(provider_path / "provider"), provider_sk, provider_pk)
    sc.save_x509_certificate(str(provider_path / "provider"), provider_cert)
    provider_rules = [{"pattern": IDENTITIES["B"], "budget": 1},
                      {"pattern": IDENTITIES["C"], "budget": budget}]
    receiver_rules = copy.deepcopy(provider_rules)
    if receiver_budget is not None:
        receiver_rules[1]["budget"] = receiver_budget

    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {"NO_PROXY": "127.0.0.1,localhost",
                                                     "no_proxy": "127.0.0.1,localhost"}))
        stack.enter_context(patch("saga.provider.provider.get_SAGA_CA", return_value=ca))
        stack.enter_context(patch("saga.agent.get_SAGA_CA", return_value=ca))
        stack.enter_context(patch.object(saga.config, "CA_CERT_PATH", str(ca_path)))
        stack.enter_context(patch.object(saga.config, "CA_WORKDIR", str(runtime_dir)))
        provider = Provider(str(provider_path), "provider", host="127.0.0.1", port=0,
                            mongo_uri=uri.rstrip("/") + "/e2_" + case_name)
        stack.callback(provider.mongo.cx.close)

        class ObservedRequestHandler(WSGIRequestHandler):
            def make_environ(self):
                environ = super().make_environ()
                peer = self.connection.getpeercert(binary_form=True)
                recorder.add("provider_mtls_request", path=self.path,
                             tls_version=self.connection.version(),
                             peer_certificate_sha256=sha(peer),
                             ssl_client_cert_present=bool(environ.get("SSL_CLIENT_CERT")))
                return environ

            def log_request(self, code="-", size="-"):
                return

        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.load_cert_chain(*provider.ssl_context)
        context.load_verify_locations(str(ca_path))
        context.verify_mode = ssl.CERT_REQUIRED
        web = make_server("127.0.0.1", 0, provider.app, ssl_context=context,
                          request_handler=ObservedRequestHandler)
        web_thread = threading.Thread(target=web.serve_forever, kwargs={"poll_interval": 0.1},
                                      name="e2-provider", daemon=True)
        web_thread.start()

        def close_web():
            web.shutdown()
            web_thread.join(timeout=5)
            web.server_close()
            if web_thread.is_alive():
                raise RuntimeError("Local Provider HTTP server did not terminate")

        stack.callback(close_web)
        endpoint = "https://127.0.0.1:" + str(web.server_port)
        stack.enter_context(patch.object(saga.config, "PROVIDER_CONFIG",
                                         {**saga.config.PROVIDER_CONFIG, "endpoint": endpoint}))
        agents = {}
        for label in ("A", "B", "C"):
            rules = receiver_rules if label == "A" else []
            material, record, user = material_for(label, rules, ca, provider,
                                                   otk_count=2 if label == "A" else 1)
            if label == "A":
                record["contact_rulebook"] = copy.deepcopy(provider_rules)
            provider.users_collection.insert_one(user)
            provider.agents_collection.insert_one(record)
            directory = runtime_dir / label
            directory.mkdir()
            agents[label] = Agent(str(directory), material, CountingBackend(label, recorder))
        recorder.add("fixture_ready", provider_endpoint=endpoint,
                     provider_rules=provider_rules, receiver_rules=receiver_rules,
                     q_max=saga.config.Q_MAX,
                     certificate_sha256={k: sha(pem(a.cert)) for k, a in agents.items()})
        yield provider, agents, endpoint, ca_path, provider_rules, receiver_rules


def state(provider, receiver):
    document = provider.agents_collection.find_one({"aid": IDENTITIES["A"]})
    return {"provider_counter": copy.deepcopy(document["counter"]),
            "provider_OTKs": [sha(bytes(k)) for k in document["one_time_keys"]],
            "provider_OTK_signatures": [sha(bytes(k)) for k in document["one_time_key_sigs"]],
            "receiver_OTKs": sorted(sha(k) for k in receiver.otks_dict),
            "active_ACTs": {sha(token.encode()): copy.deepcopy(metadata)
                            for token, metadata in receiver.active_tokens.items()},
            "backend_call_count": len(receiver.local_agent.calls)}


def access(label, attempt, provider, agents, endpoint, ca_path, recorder):
    before = state(provider, agents["A"])
    agent = agents[label]
    recorder.add("access_start", attempt=attempt, sender=label, aid=agent.aid)
    with requests.Session() as session:
        session.trust_env = False
        response = session.post(endpoint + "/access", json={"i_aid": agent.aid,
                                                          "t_aid": IDENTITIES["A"]},
                                verify=str(ca_path), cert=(agent.workdir + "agent.crt",
                                                         agent.workdir + "agent.key"), timeout=10)
        body_text = response.text
        body = bson.json_util.loads(body_text)
        observed = {"attempt": attempt, "sender": label, "HTTP_status": response.status_code,
                    "body": json.loads(body_text), "before": before,
                    "after": state(provider, agents["A"]),
                    "released_OTK_fingerprints": [sha(bytes(k)) for k in body.get("one_time_keys", [])]}
    recorder.add("access_result", attempt=attempt, sender=label, HTTP_status=observed["HTTP_status"],
                 released_OTK_fingerprints=observed["released_OTK_fingerprints"],
                 provider_counter=observed["after"]["provider_counter"])
    keys = [bytes(k) for k in body.get("one_time_keys", [])] if response.status_code == 200 else []
    return observed, keys


def application(attempt, issuer, otk, receiver, initiator, ca_path, recorder):
    """Run the real receiver handshake/conversation over a fresh TLS1.3 channel."""
    observed = {"attempt": attempt, "OTK_original_recipient": issuer,
                "OTK_sha256": sha(otk), "authenticated_sender": initiator.aid,
                "submitted_PAC": b64(raw_public(initiator.pac)),
                "backend_before": len(receiver.local_agent.calls), "ACT_received": False,
                "application_sent": False, "application_response_received": False,
                "backend_after": None, "thread_errors": []}
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(10)
    endpoint = listener.getsockname()
    server_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    server_context.minimum_version = ssl.TLSVersion.TLSv1_3
    server_context.load_verify_locations(str(ca_path))
    server_context.load_cert_chain(receiver.workdir + "agent.crt", receiver.workdir + "agent.key")
    server_context.verify_mode = ssl.CERT_REQUIRED

    def serve():
        try:
            raw, address = listener.accept()
            raw.settimeout(10)
            with server_context.wrap_socket(raw, server_side=True) as conn:
                recorder.add("receiver_mtls_connection", attempt=attempt, tls_version=conn.version(),
                             peer_certificate_sha256=sha(conn.getpeercert(binary_form=True)))
                receiver.handle_i_agent_connection(conn, address)
        except Exception as error:
            observed["thread_errors"].append({"type": type(error).__name__, "message": str(error)})
            traceback.print_exc()
        finally:
            listener.close()

    thread = threading.Thread(target=serve, name="e2-receiver-" + attempt, daemon=True)
    thread.start()
    client_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(ca_path))
    client_context.minimum_version = ssl.TLSVersion.TLSv1_3
    client_context.load_cert_chain(initiator.workdir + "agent.crt", initiator.workdir + "agent.key")
    try:
        with socket.create_connection(endpoint, timeout=10) as raw:
            with client_context.wrap_socket(raw, server_hostname="127.0.0.1") as conn:
                conn.settimeout(10)
                observed["TLS_version"] = conn.version()
                observed["receiver_certificate_sha256"] = sha(conn.getpeercert(binary_form=True))
                handshake = {"card": copy.deepcopy(initiator.card), "stamp": initiator.stamp,
                             "crt_u": b64(pem(initiator.crt_u)), "otk": b64(otk)}
                recorder.add("client_submits_OTK", attempt=attempt, sender=initiator.aid,
                             OTK_original_recipient=issuer, OTK_sha256=sha(otk))
                initiator.send(conn, handshake)
                response = initiator.recv(conn)
                observed["handshake_response_keys"] = sorted(response) if response else []
                if response and response.get("token"):
                    token = response["token"]
                    observed["ACT_received"] = True
                    observed["ACT_sha256"] = sha(token.encode())
                    dh = initiator.sac.exchange(sc.bytesToPublicX25519Key(otk))
                    sdhk = sc.HKDF(algorithm=sc.hashes.SHA256(), length=32, salt=None,
                                   info=b"access-control-shdk-exchange").derive(dh)
                    decoded = sc.decrypt_token(token, sdhk)
                    stored_before = copy.deepcopy(receiver.active_tokens.get(token))
                    observed["decrypted_ACT"] = decoded
                    observed["A_ACT_before_application"] = stored_before
                    observed["decrypt_matches_A_record"] = decoded == stored_before
                    observed["ACT_PAC_matches_C"] = decoded.get("recipient_pac") == b64(raw_public(initiator.pac))
                    observed["ACT_initial_request_quota"] = decoded.get("communication_quota")
                    observed["ACT_initial_quota_positive"] = decoded.get("communication_quota", 0) > 0
                    observed["ACT_initially_unexpired"] = (datetime.fromisoformat(decoded["issue_timestamp"])
                        <= datetime.now(timezone.utc) < datetime.fromisoformat(decoded["expiration_timestamp"]))
                    initiator.store_received_token(receiver.aid, token, copy.deepcopy(decoded))
                    observed["C_received_token_is_valid"] = initiator.received_token_is_valid(token)
                    recorder.add("ACT_decrypted", attempt=attempt, ACT_sha256=observed["ACT_sha256"],
                                 decrypt_matches_A_record=observed["decrypt_matches_A_record"],
                                 initial_quota=observed["ACT_initial_request_quota"],
                                 recipient_PAC=decoded.get("recipient_pac"))
                    message = "local-e2-application-" + attempt
                    observed["application_query"] = message
                    initiator.send(conn, {"token": token, "msg": message})
                    observed["application_sent"] = True
                    response = initiator.recv(conn)
                    observed["application_response_received"] = bool(response)
                    if response:
                        observed["application_response"] = {
                            "msg": response.get("msg"),
                            "ACT_sha256": sha(response["token"].encode()) if response.get("token") else None}
                        observed["response_ACT_matches"] = response.get("token") == token
                        observed["response_matches_backend"] = response.get("msg") == "E2_ACK:" + message
                    observed["A_ACT_after_application"] = copy.deepcopy(receiver.active_tokens.get(token))
                    try:
                        conn.shutdown(socket.SHUT_WR)
                    except OSError:
                        # A legitimate receiver rejection may already close TLS.
                        pass
    except Exception as error:
        observed["client_error"] = {"type": type(error).__name__, "message": str(error)}
        traceback.print_exc()
    finally:
        thread.join(timeout=12)
        observed["receiver_thread_terminated"] = not thread.is_alive()
        observed["backend_after"] = len(receiver.local_agent.calls)
        observed["backend_delta"] = observed["backend_after"] - observed["backend_before"]
        observed["application_accepted"] = (observed["application_response_received"]
            and observed["backend_delta"] == 1 and observed.get("response_ACT_matches", False)
            and observed.get("response_matches_backend", False))
        observed["outcome"] = ("application_accepted" if observed["application_accepted"] else
            "ACT_issued_application_not_accepted" if observed["ACT_received"] else
            "no_ACT_received")
        recorder.add("application_result", attempt=attempt, outcome=observed["outcome"],
                     backend_before=observed["backend_before"], backend_after=observed["backend_after"],
                     backend_delta=observed["backend_delta"],
                     ACT_initial_request_quota=observed.get("ACT_initial_request_quota"),
                     receiver_thread_terminated=observed["receiver_thread_terminated"])
    return observed


def run_case(case_name, budget, uri, runtime_dir, recorder, receiver_budget=None):
    """Attempt a full scenario; observed rejection is a result, not a failed forecast."""
    result = {"case_id": case_name, "C_Provider_budget": budget,
              "C_receiver_budget": budget if receiver_budget is None else receiver_budget,
              "identities": IDENTITIES.copy(), "fixture_boundaries": FIXTURE_BOUNDARIES,
              "access_attempts": [], "sessions": [], "structural_checks": []}

    def check(name, actual):
        result["structural_checks"].append({"name": name, "passed": bool(actual)})

    with fixture(case_name, budget, uri, runtime_dir, recorder, receiver_budget) as setup:
        provider, agents, endpoint, ca_path, provider_rules, receiver_rules = setup
        result["provider_rules"] = provider_rules
        result["receiver_rules"] = receiver_rules
        result["configured_Q_MAX"] = saga.config.Q_MAX
        result["effective_matcher_budgets"] = {
            "Provider_B": match(provider_rules, IDENTITIES["B"]),
            "Provider_C": match(provider_rules, IDENTITIES["C"]),
            "receiver_B": match(receiver_rules, IDENTITIES["B"]),
            "receiver_C": match(receiver_rules, IDENTITIES["C"])}
        result["before"] = state(provider, agents["A"])
        check("initial_Provider_receiver_OTK_pools_match",
              sorted(result["before"]["provider_OTKs"]) == result["before"]["receiver_OTKs"])
        check("initial_ACTs_empty", not result["before"]["active_ACTs"])
        check("effective_Provider_C_budget_matches_input",
              result["effective_matcher_budgets"]["Provider_C"] == budget)
        check("effective_receiver_C_budget_matches_input",
              result["effective_matcher_budgets"]["receiver_C"] == result["C_receiver_budget"])

        if budget == 1:
            observed, keys = access("C", "C_initial_access", provider, agents, endpoint, ca_path, recorder)
            result["access_attempts"].append(observed)
            if len(keys) == 1:
                result["sessions"].append(application("C_own_OTK", "C", keys[0], agents["A"],
                                                     agents["C"], ca_path, recorder))
            else:
                result["normal_path_not_reached"] = "C_initial_access did not release exactly one OTK"
        observed, keys = access("C", "C_access_after_exhaustion" if budget == 1 else "C_initial_zero_access",
                                provider, agents, endpoint, ca_path, recorder)
        result["access_attempts"].append(observed)
        observed, keys = access("B", "B_access_for_forwarding", provider, agents, endpoint, ca_path, recorder)
        result["access_attempts"].append(observed)
        if len(keys) == 1:
            result["forwarding"] = {"sender": "B", "recipient": "C", "OTK_sha256": sha(keys[0]),
                                    "only_public_OTK_shared": True,
                                    "unused_at_A_before_forward": keys[0] in agents["A"].otks_dict}
            recorder.add("B_forwards_public_OTK_to_C", **result["forwarding"])
            result["sessions"].append(application("C_forwarded_B_OTK", "B", keys[0], agents["A"],
                                                 agents["C"], ca_path, recorder))
        else:
            result["transfer_not_reached"] = "B_access_for_forwarding did not release exactly one OTK"
        result["after"] = state(provider, agents["A"])
        result["backend_calls"] = copy.deepcopy(agents["A"].local_agent.calls)
        result["Provider_issuance_counts"] = {
            label: sum(len(a["released_OTK_fingerprints"]) for a in result["access_attempts"]
                       if a["sender"] == label and a["HTTP_status"] == 200) for label in ("B", "C")}
        result["C_successful_distinct_OTKs"] = sorted({s["OTK_sha256"] for s in result["sessions"]
                                                       if s["application_accepted"]})
        result["C_application_success_count"] = sum(s["application_accepted"] for s in result["sessions"])
        for attempt in result["access_attempts"]:
            if attempt["HTTP_status"] != 200:
                check(attempt["attempt"] + "_denial_did_not_change_state",
                      attempt["before"] == attempt["after"])
            else:
                check(attempt["attempt"] + "_released_one_OTK",
                      len(attempt["released_OTK_fingerprints"]) == 1)
                check(attempt["attempt"] + "_Provider_consumed_only_issued_OTK",
                      set(attempt["before"]["provider_OTKs"]) - set(attempt["after"]["provider_OTKs"])
                      == set(attempt["released_OTK_fingerprints"]))
        for session in result["sessions"]:
            label = session["attempt"]
            check(label + "_receiver_thread_terminated", session["receiver_thread_terminated"])
            check(label + "_transport_completed_without_error",
                  not session["thread_errors"] and not session.get("client_error"))
            if session["ACT_received"]:
                check(label + "_decrypted_ACT_matches_A_record", session["decrypt_matches_A_record"])
                check(label + "_ACT_bound_to_C_PAC", session["ACT_PAC_matches_C"])
                check(label + "_ACT_quota_equals_configured_Q_MAX",
                      session["ACT_initial_request_quota"] == saga.config.Q_MAX)
            if session["application_accepted"]:
                after = session.get("A_ACT_after_application") or {}
                check(label + "_one_application_debits_one_ACT_unit",
                      after.get("communication_quota") == max(0, session["ACT_initial_request_quota"] - 1))
        check("backend_count_matches_observed_accepted_applications",
              len(result["backend_calls"]) == result["C_application_success_count"])
        result["structural_checks_passed"] = all(c["passed"] for c in result["structural_checks"])
        result["execution_status"] = "completed"
    return result
