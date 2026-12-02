#!/usr/bin/env python3
"""Synthetic ARM test of the P905i diagnostic UART MMIO transmit path."""
import argparse, pathlib, shutil, subprocess, tempfile, time, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from p905i_qemu import NOR, NOR_SHA256, check, sha256
def main():
 p=argparse.ArgumentParser(); p.add_argument("qemu",type=pathlib.Path); a=p.parse_args(); q=str(a.qemu.resolve())
 with tempfile.TemporaryDirectory(prefix="p905i-uart-") as d:
  w=pathlib.Path(d); nor=w/"nor.bin"; shutil.copyfile(NOR,nor); check(sha256(nor)==NOR_SHA256,"NOR hash mismatch"); nor.chmod(0o400)
  obj=w/"g.o"; elf=w/"g.elf"; raw=w/"g.bin"; log=w/"uart.log"; src=pathlib.Path(__file__).with_name("uart_mmio_guest.S")
  subprocess.run(["arm-linux-gnueabi-as","-march=armv6","-o",obj,src],check=True); subprocess.run(["arm-linux-gnueabi-ld","-Ttext=0xa0000000","--entry=_start","-o",elf,obj],check=True); subprocess.run(["arm-linux-gnueabi-objcopy","-O","binary","--only-section=.text",elf,raw],check=True)
  code=raw.read_bytes(); cmd=[q,"-M","p905i,usb=off,dump-guest-core=off","-accel","tcg,one-insn-per-tb=on","-bios",str(nor),"-nodefaults","-nic","none","-display","none","-serial",f"file:{log}","-monitor","none","-no-reboot"]
  for i in range(0,len(code),8):
   b=code[i:i+8]; cmd += ["-device",f"loader,addr={0xa0000000+i:#x},data={int.from_bytes(b.ljust(8,b'\0'),'little'):#x},data-len={len(b)}"]
  cmd += ["-device","loader,addr=0xa0000000,cpu-num=0"]
  proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  try:
   deadline=time.time()+5
   while time.time()<deadline and (not log.exists() or b"P905I UART GUEST OK\r\n" not in log.read_bytes()): time.sleep(.02)
   check(log.exists() and log.read_bytes()==b"P905I UART GUEST OK\r\n","UART host log mismatch: "+(log.read_bytes().decode(errors="replace") if log.exists() else "no output"))
   print("Synthetic ARM guest UART output matched host log byte-for-byte.")
  finally: proc.terminate(); proc.wait(timeout=3)
  check(sha256(nor)==NOR_SHA256,"QEMU changed disposable NOR")
if __name__=="__main__":
 try: main()
 except Exception as e: sys.exit(str(e))
