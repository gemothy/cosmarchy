"""Build a Linux-slot candidate from the verified NT36672 reference image. Never writes a device."""
from pathlib import Path
from hashlib import sha256, sha1
from subprocess import check_output, run
from tempfile import TemporaryDirectory
import argparse, struct, zlib

HERE = Path(__file__).resolve().parent
REFERENCE = "0293787165ae6b819efb99ee8f19c1fe68dc92d20e0850af556c8453f84d818d"
STOCK = "532e60608ff3516b712400ef178a80d3842c95709a06ab7ba12522f750283d5a"

def require(ok, why):
    if not ok:
        raise ValueError(why)

def get(tree, path, name, fmt="s"):
    return check_output(["fdtget", "-t", fmt, tree, path, name], text=True).strip()

def canonical(tree):
    return check_output(["dtc","-q","-s","-I","dtb","-O","dts",tree])

def build(a, d):
    image = a.slot.read_bytes()
    require(sha256(image).hexdigest() == REFERENCE, "unknown reference image")
    require(sha256(a.stock.read_bytes()).hexdigest() == STOCK, "stock DTBO does not match")
    k, _, r, _, second, _, _, page = struct.unpack_from("<8I",image,8)
    require(image[:8] == b"ANDROID!" and second == 0 and page == 2048, "unexpected boot header")
    kernel = image[page:page+k]
    dec = zlib.decompressobj(wbits=31)
    dec.decompress(kernel)
    tree = dec.unused_data
    require(dec.eof and tree[:4] == bytes.fromhex("d00dfeed"), "missing appended DTB")
    base, new = d/"base.dtb", d/"new.dtb"
    base.write_bytes(tree)
    require(get(base,"/soc/auxadc@11001000","status") == "okay","missing active ADC")
    keys = get(base,"/__symbols__","mt6358keys")
    for prop in ("mediatek,long-press-mode","power-off-time-sec"):
        require(get(base,keys,prop,"x") == "1", "power key changed")
    draft = (HERE/"mt6771-cosmo-md1-draft.dtsi").read_text()
    # Do not override the auxiliary ADC label. Stock LK points that label at an inert sink.
    node = draft.split("/ {\n\tmd1: ",1)[1].split("\n};",1)[0]
    node = node.replace('status = "disabled"', 'status = "okay"')
    src = """/dts-v1/;
/plugin/;
#include <dt-bindings/interrupt-controller/arm-gic.h>
#include <dt-bindings/clock/mt8183-clk.h>
#include <dt-bindings/reset/mt8183-resets.h>
&{/} { #address-cells = <2>; #size-cells = <2>;
""" + node + "\n};\n"
    pre = check_output(["cc","-E","-P","-nostdinc","-undef","-D__DTS__","-I",a.include,
                        "-x","assembler-with-cpp","-"],input=src.encode())
    overlay = d/"md1.dtbo"
    run(["dtc","-@","-Wno-interrupts_property","-I","dts","-O","dtb","-o",overlay],input=pre,check=True)
    run(["fdtoverlay","-i",base,"-o",new,overlay],check=True)
    modem = "/modem@10014000"
    require(get(new,modem,"status")=="okay" and get(new,modem,"compatible")=="cosmo,mt6771-md1-draft", "wrong modem")
    require(get(new,modem,"interrupts","x")=="0 97 8 0 98 8 0 ad 4 0 11b 2","IRQ mapping")
    for i in ("infracfg","topckgen","apmixedsys","scpsys","mt6358_vmodem_reg"):
        target = get(base,"/__symbols__",i)
        require(target.startswith("/soc/"),"unexpected target")
        phandle = get(base,target,"phandle","x")
        prop = "vmodem-supply" if i.startswith("mt6358") else "mediatek,"+i
        require(get(new,modem,prop,"x")==phandle, "phandle mismatch")
        if i=="infracfg":
            for field,ids in [("clocks",[54,45,48,37,38,92,93]),("resets",[104,70,98])]:
                require(get(new,modem,field,"x").split()==[v for n in ids for v in (phandle,format(n,"x"))],field)
    check = d/"remove.dtb"
    check.write_bytes(new.read_bytes())
    run(["fdtput","-r",check,modem],check=True)
    require(canonical(base)==canonical(check),"non-modem change")
    # Grow into existing kernel page padding only. Keep the ramdisk offset unchanged.
    pos = page+k-len(tree)
    start = page+((k+page-1)//page)*page
    require(not any(image[page+k:start]),"nonzero kernel padding")
    check.write_bytes(new.read_bytes())
    size = pos+check.stat().st_size-page
    require(k<=size<=start-page,"DTB exceeds kernel page")
    noop = d/"noop.dtbo"
    run(["dtc","-@","-I","dts","-O","dtb","-o",noop,a.port/"dtbo/cosmo-noop.dts"],check=True)
    run(["python3",a.port/"bin/lk-stock-dtbo.py","check",check,a.stock,noop],check=True)
    out = bytearray(image)
    out[pos:page+size] = check.read_bytes()
    struct.pack_into("<I",out,8,size)
    digest = sha1()
    for data in (out[page:page+size],out[start:start+r],b""):
        digest.update(data+struct.pack("<I",len(data)))
    out[576:596] = digest.digest()
    require(out[:8]==image[:8] and out[12:576]==image[12:576] and out[596:pos]==image[596:pos] and out[page+size:]==image[page+size:],"unrelated change")
    with a.output.open("xb") as dest:
        dest.write(out)
    print("Candidate",sha256(out).hexdigest(),"DTB offset",pos,"length",check.stat().st_size)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("slot","stock","include","port","output"):
        parser.add_argument(key,type=Path)
    with TemporaryDirectory() as tmp:
        build(parser.parse_args(),Path(tmp))
