/* Independent ARMv6 synthetic GPIO read-modify-write guest. */
.syntax unified
.cpu arm1136jf-s
.arm
.text
.global _start
.global _finished
_start:
    ldr r0, =0x10000000
    ldr r1, [r0]
    bic r1, r1, #0x2           @ Clear bit 1, preserving the other bits.
    str r1, [r0]
    ldr r2, [r0]
    ldr r3, =0xa5a55a58
    mov r4, #1
    cmp r2, r3
    movne r4, #0

    ldr r0, =0x10000000
    ldr r1, [r0, #4]
    orr r1, r1, #0x2           @ Set bit 1, preserving the other bits.
    str r1, [r0, #4]
    ldr r5, [r0, #4]
    ldr r3, =0x1234567a
    cmp r5, r3
    movne r4, #0

    ldr r6, =0x80001000
    str r2, [r6]                @ Record actual readback values for the host.
    str r5, [r6, #4]
    str r4, [r6, #8]            @ 1 means all guest-side comparisons passed.
_finished:
    b _finished
