.syntax unified
.arch armv6
.text
.global _start
.extern clock_guest_main
_start:
    ldr sp, =0x80fff000
    bl clock_guest_main
1:
    b 1b
