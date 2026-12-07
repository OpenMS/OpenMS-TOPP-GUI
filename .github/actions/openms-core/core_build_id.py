#!/usr/bin/env python3
# Copyright (c) 2002-present, OpenMS Inc. -- EKU Tuebingen, ETH Zurich, and FU Berlin
# SPDX-License-Identifier: BSD-3-Clause
#
# --------------------------------------------------------------------------
# $Maintainer: Timo Sachsenberg $
# $Authors: Timo Sachsenberg $
# --------------------------------------------------------------------------
"""Prints the build identity of the OpenMS core library of an OpenMS prefix.

  core_build_id.py <prefix>

<prefix> is an extracted OpenMS SDK or an installation of OpenMS. The output is one
line, "<library> <identity>", for the first of lib/libOpenMS.so, lib/libOpenMS.dylib and
bin/OpenMS.dll that exists (symbolic links resolved). The identity is fixed when the
library is linked, so the SDK and the installer of one build of OpenMS give the same
one, and two builds (two runs of the same day with the same version string) different
ones:
  ELF      the GNU build ID (as tools/ci/payload.py check-core of OpenMS-MetaProSIP and
           cmake/stage_artifact.cmake of OpenMS-Distribution use on Linux)
  Mach-O   the LC_UUID of each architecture (code signing keeps it)
  PE       the TimeDateStamp and SizeOfImage of the image (the key of a symbol server;
           Authenticode signing keeps both), and the GUID and age of its CodeView
           (PDB) record if it has one
Exit code 1 if no core library is found or it has no identity. Only the headers and the
note or load command that hold the identity are read, in time linear in the file size: a
file in which they cannot be read, or do not fit, gives no identity; the rest of the file
is not checked.

Only reads the files (no tool of the platform needed, no code of them run).
"""
import os
import struct
import sys

CANDIDATES = ("lib/libOpenMS.so", "lib/libOpenMS.dylib", "bin/OpenMS.dll")


def elf_id(data):
    cls, enc = data[4], data[5]
    if cls not in (1, 2) or enc not in (1, 2):
        return None
    end = "<" if enc == 1 else ">"
    if cls == 2:
        phoff, = struct.unpack_from(end + "Q", data, 0x20)
        phentsize, phnum = struct.unpack_from(end + "HH", data, 0x36)
    else:
        phoff, = struct.unpack_from(end + "I", data, 0x1C)
        phentsize, phnum = struct.unpack_from(end + "HH", data, 0x2A)
    if phentsize < (56 if cls == 2 else 32) or phnum == 0xFFFF:  # Phdr size; PN_XNUM
        return None
    # the notes of a real library lie in the file, once each: never scan more bytes
    # than the file has (a corrupt header could make the segments overlap)
    budget = len(data)
    for i in range(phnum):
        ph = phoff + i * phentsize
        p_type, = struct.unpack_from(end + "I", data, ph)
        if p_type != 4:  # PT_NOTE
            continue
        if cls == 2:
            offset, = struct.unpack_from(end + "Q", data, ph + 8)
            size, = struct.unpack_from(end + "Q", data, ph + 32)
        else:
            offset, = struct.unpack_from(end + "I", data, ph + 4)
            size, = struct.unpack_from(end + "I", data, ph + 16)
        pos, stop = offset, min(offset + size, len(data))
        budget -= max(stop - pos, 0)
        if budget < 0:
            return None
        while pos + 12 <= stop:
            namesz, descsz, n_type = struct.unpack_from(end + "III", data, pos)
            name_at = pos + 12
            desc_at = name_at + ((namesz + 3) & ~3)
            if n_type == 3 and namesz == 4 and data[name_at:name_at + 4] == b"GNU\0":  # NT_GNU_BUILD_ID
                if descsz == 0 or desc_at + descsz > stop:
                    return None
                return "build-id:" + data[desc_at:desc_at + descsz].hex()
            pos = desc_at + ((descsz + 3) & ~3)
    return None


def macho_uuid(data, offset):
    magic = data[offset:offset + 4]
    if magic == b"\xcf\xfa\xed\xfe":
        end, header = "<", 32
    elif magic == b"\xce\xfa\xed\xfe":
        end, header = "<", 28
    elif magic == b"\xfe\xed\xfa\xcf":
        end, header = ">", 32
    elif magic == b"\xfe\xed\xfa\xce":
        end, header = ">", 28
    else:
        return None
    ncmds, = struct.unpack_from(end + "I", data, offset + 16)
    pos = offset + header
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from(end + "II", data, pos)
        if cmd == 0x1B:  # LC_UUID
            if cmdsize < 24 or pos + 24 > len(data):
                return None
            return data[pos + 8:pos + 24].hex()
        if cmdsize < 8:
            return None
        pos += cmdsize
    return None


def macho_id(data):
    magic, = struct.unpack_from(">I", data, 0)
    if magic in (0xCAFEBABE, 0xCAFEBABF):  # universal binary: every architecture
        count, = struct.unpack_from(">I", data, 4)
        if count > 64:  # 0xCAFEBABE is also the magic of a Java class file
            return None
        uuids = []
        for i in range(count):
            if magic == 0xCAFEBABE:
                offset, = struct.unpack_from(">I", data, 8 + i * 20 + 8)
            else:
                offset, = struct.unpack_from(">Q", data, 8 + i * 32 + 8)
            uuid = macho_uuid(data, offset)
            if uuid is None:
                return None
            uuids.append(uuid)
        return "uuid:" + ",".join(sorted(uuids))
    uuid = macho_uuid(data, 0)
    return "uuid:" + uuid if uuid else None


def pe_id(data):
    pe, = struct.unpack_from("<I", data, 0x3C)
    if data[pe:pe + 4] != b"PE\0\0":
        return None
    coff = pe + 4
    nsections, = struct.unpack_from("<H", data, coff + 2)
    timestamp, = struct.unpack_from("<I", data, coff + 4)
    optsize, = struct.unpack_from("<H", data, coff + 16)
    opt = coff + 20
    magic, = struct.unpack_from("<H", data, opt)
    if magic not in (0x10B, 0x20B):
        return None
    size_of_image, = struct.unpack_from("<I", data, opt + 56)
    identity = "pe:%08X%x" % (timestamp, size_of_image)
    datadirs = opt + (112 if magic == 0x20B else 96)
    ndirs, = struct.unpack_from("<I", data, datadirs - 4)
    if ndirs > 6:
        debug_rva, debug_size = struct.unpack_from("<II", data, datadirs + 6 * 8)
        sections = [struct.unpack_from("<IIII", data, opt + optsize + i * 40 + 8)
                    for i in range(nsections)]

        def file_offset(rva):
            for vsize, vaddr, rawsize, rawptr in sections:
                if vaddr <= rva < vaddr + max(vsize, rawsize):
                    return rva - vaddr + rawptr
            return None

        at = file_offset(debug_rva) if debug_size else None
        for i in range((debug_size // 28) if at is not None else 0):
            d_type, = struct.unpack_from("<I", data, at + i * 28 + 12)
            rawptr, = struct.unpack_from("<I", data, at + i * 28 + 24)
            if d_type == 2 and data[rawptr:rawptr + 4] == b"RSDS":  # CodeView, PDB 7.0
                guid = data[rawptr + 4:rawptr + 20].hex()
                age, = struct.unpack_from("<I", data, rawptr + 20)
                identity += ",pdb:%s%x" % (guid, age)
                break
    return identity


def build_id(path):
    with open(path, "rb") as f:
        data = f.read()
    try:
        if data[:4] == b"\x7fELF":
            return elf_id(data)
        if data[:2] == b"MZ":
            return pe_id(data)
        return macho_id(data)
    except (struct.error, IndexError, OverflowError, ValueError):
        return None  # truncated or not what its header says


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: core_build_id.py <prefix>")
    prefix = sys.argv[1]
    for candidate in CANDIDATES:
        path = os.path.join(prefix, *candidate.split("/"))
        if os.path.exists(path):
            identity = build_id(os.path.realpath(path))
            if not identity:
                sys.exit("ERROR: %s has no build identity" % path)
            sys.stdout.write("%s %s\n" % (candidate, identity))
            return
    sys.exit("ERROR: %s has none of %s" % (prefix, ", ".join(CANDIDATES)))


if __name__ == "__main__":
    main()
