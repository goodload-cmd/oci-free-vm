#!/usr/bin/env python3
"""Oracle Always Free VM (ARM A1) banane ki **ek koshish** — GitHub Actions ke liye.

Local laptop wale `create_server.py` ka hi kaam hai, bas config GitHub Secrets se
aati hai. Ek run = ek koshish. Capacity na mile to chup-chaap nikal jaata hai
(exit 0), taaki workflow laal na ho. VM ban gayi (ya pehle se ho) to `result.json`
likhta hai — workflow usse ek Issue khol deta hai, jiska mail aapko chala jaata hai.

Zaroori Secrets (repo > Settings > Secrets and variables > Actions):
  OCI_USER_OCID      — OCI user ka ocid1.user...
  OCI_TENANCY_OCID   — tenancy ka ocid1.tenancy...
  OCI_FINGERPRINT    — API key ka fingerprint
  OCI_KEY            — API private key (.pem) ka poora content
  SSH_PUBLIC_KEY     — ssh-key-....key.pub ka content
  OCI_REGION         — (optional, default ap-hyderabad-1)

Kabhi paid shape nahi: sirf VM.Standard.A1.Flex, 2 OCPU / 12 GB (Always Free).
"""
import json
import os
import re
import sys
import time

import oci

NAME = os.environ.get("VM_NAME", "hermes-server")
AD_NAME = os.environ.get("OCI_AD", "qcDA:AP-HYDERABAD-1-AD-1")
SHAPE = "VM.Standard.A1.Flex"
OCPUS = float(os.environ.get("VM_OCPUS", "2"))
MEMORY_GB = float(os.environ.get("VM_MEMORY_GB", "12"))
IMAGE_PREFIX = os.environ.get("IMAGE_PREFIX", "Canonical-Ubuntu-24.04-aarch64")
SUBNET_NAME = os.environ.get("SUBNET_NAME", "subnet-20261129-1748")
VCN_NAME = os.environ.get("VCN_NAME", "vcn-20261129-1748")
RESULT_PATH = os.environ.get("RESULT_PATH", "result.json")


def build_config():
    need = ["OCI_USER_OCID", "OCI_TENANCY_OCID", "OCI_FINGERPRINT", "OCI_KEY"]
    missing = [k for k in need if not os.environ.get(k)]
    if missing:
        print("MISSING-SECRETS: " + ", ".join(missing))
        sys.exit(0)
    region = os.environ.get("OCI_REGION") or "ap-hyderabad-1"
    key = os.environ["OCI_KEY"]
    # OCI console se copy karte waqt PEM ke baad koi faltu line (jaise "OCI_API_KEY")
    # lag jati hai — usse kaat do, warna kabhi-kabhi parse fail hota hai.
    m = re.search(r"-----BEGIN [^-]+-----.*?-----END [^-]+-----", key, re.S)
    if m:
        key = m.group(0)
    if not key.endswith("\n"):
        key += "\n"
    kp = os.path.expanduser("~/.oci/oci_api_key.pem")
    os.makedirs(os.path.dirname(kp), exist_ok=True)
    with open(kp, "w", encoding="utf-8") as f:
        f.write(key)
    os.chmod(kp, 0o600)
    cfg = {
        "user": os.environ["OCI_USER_OCID"],
        "fingerprint": os.environ["OCI_FINGERPRINT"],
        "tenancy": os.environ["OCI_TENANCY_OCID"],
        "region": region,
        "key_file": kp,
    }
    with open(os.path.expanduser("~/.oci/config"), "w", encoding="utf-8") as f:
        f.write("[DEFAULT]\n")
        f.write(f"user={cfg['user']}\n")
        f.write(f"fingerprint={cfg['fingerprint']}\n")
        f.write(f"tenancy={cfg['tenancy']}\n")
        f.write(f"region={cfg['region']}\n")
        f.write(f"key_file={cfg['key_file']}\n")
    return cfg


def resolve_subnet(net, tenancy):
    vcns = [v for v in net.list_vcns(tenancy).data if v.display_name == VCN_NAME]
    vcn_ids = {v.id for v in vcns}
    subs = [s for s in net.list_subnets(tenancy).data
            if s.display_name == SUBNET_NAME and s.vcn_id in vcn_ids]
    if not subs:
        raise RuntimeError(f"subnet {SUBNET_NAME} ({VCN_NAME}) nahi mila")
    score = {v.id: (v.time_created or 0) for v in vcns}
    subs.sort(key=lambda s: str(score.get(s.vcn_id, 0)), reverse=True)
    return subs[0]


def resolve_image(comp, tenancy):
    imgs = comp.list_images(
        tenancy, operating_system="Canonical Ubuntu", shape=SHAPE,
        sort_by="TIMECREATED", sort_order="DESC").data
    for i in imgs:
        if i.display_name.startswith(IMAGE_PREFIX) and "aarch64" in i.display_name:
            return i
    raise RuntimeError("Canonical Ubuntu 24.04 aarch64 image nahi mili")


def find_existing(comp, tenancy):
    for inst in comp.list_instances(tenancy).data:
        if inst.display_name == NAME:
            return inst
    return None


def public_ip_of(comp, instance_id, tries=12, pause=10):
    for _ in range(tries):
        try:
            for v in comp.list_vnics(instance_id).data:
                if v.public_ip:
                    return v.public_ip
        except oci.exceptions.ServiceError:
            pass
        time.sleep(pause)
    return None


def wait_running(comp, instance_id, timeout_s=900):
    deadline = time.time() + timeout_s
    inst = comp.get_instance(instance_id).data
    while time.time() < deadline:
        if inst.lifecycle_state in ("RUNNING", "STOPPED", "TERMINATED", "FAILED"):
            return inst
        time.sleep(10)
        inst = comp.get_instance(instance_id).data
    return inst


def done(cfg, inst, ip, note=""):
    info = {
        "ok": True,
        "note": note,
        "name": inst.display_name,
        "instance_id": inst.id,
        "state": inst.lifecycle_state,
        "public_ip": ip,
        "shape": f"{inst.shape} ({OCPUS:.0f} OCPU / {MEMORY_GB:.0f} GB, Always Free)",
        "availability_domain": inst.availability_domain,
        "region": cfg["region"],
        "ssh": f"ssh -i <private key> ubuntu@{ip}" if ip else None,
        "created": str(inst.time_created),
    }
    try:
        with open(RESULT_PATH, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=1, ensure_ascii=False)
    except OSError:
        pass
    print("=== DONE ===")
    print(json.dumps(info, ensure_ascii=False, indent=1))


def main():
    cfg = build_config()
    tenancy = cfg["tenancy"]
    comp = oci.core.ComputeClient(cfg)
    net = oci.core.VirtualNetworkClient(cfg)

    existing = find_existing(comp, tenancy)
    if existing:
        ip = getattr(existing, "public_ip", None) or public_ip_of(comp, existing.id)
        done(cfg, existing, ip, note="pehle se maujood")
        return 0

    subnet = resolve_subnet(net, tenancy)
    image = resolve_image(comp, tenancy)
    pubkey = (os.environ.get("SSH_PUBLIC_KEY") or "").strip()
    if not pubkey:
        print("MISSING-SECRETS: SSH_PUBLIC_KEY")
        return 0

    details = oci.core.models.LaunchInstanceDetails(
        compartment_id=tenancy,
        availability_domain=AD_NAME,
        display_name=NAME,
        shape=SHAPE,
        shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
            ocpus=OCPUS, memory_in_gbs=MEMORY_GB),
        source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=image.id),
        subnet_id=subnet.id,
        create_vnic_details=oci.core.models.CreateVnicDetails(
            subnet_id=subnet.id, assign_public_ip=True),
        metadata={"ssh_authorized_keys": pubkey},
    )

    try:
        inst = comp.launch_instance(details).data
    except oci.exceptions.ServiceError as e:
        msg = e.message or ""
        low = msg.lower()
        if "capacity" in low:
            print(f"OUT_OF_CAPACITY (500): {msg}")
        elif e.status == 429 or (e.code or "") in ("TooManyRequests", "TooManyRequest"):
            print(f"THROTTLED (429): {msg}")
        elif e.status and e.status >= 500:
            print(f"SERVER_ERROR ({e.status}): {msg}")
        else:
            print(f"FATAL ({e.code} {e.status}): {msg}")
        return 0
    except Exception as e:
        print(f"EXCEPTION: {e!r}")
        return 0

    inst = wait_running(comp, inst.id)
    ip = public_ip_of(comp, inst.id)
    done(cfg, inst, ip)
    return 0


if __name__ == "__main__":
    sys.exit(main())
