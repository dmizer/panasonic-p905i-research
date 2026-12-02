/* Synthetic ARMv6 guest: 8x8 RGB888-in-32-bit pixels, generated in software. */
.syntax unified
.arch armv6
.text
.global _start
_start:
    ldr r0, =0x10000000
    mov r1, #8
    str r1, [r0, #0x00]
    str r1, [r0, #0x04]
    mov r1, #32
    str r1, [r0, #0x08]
    mov r1, #1
    str r1, [r0, #0x0c]

    ldr r3, =0x10001000
    mov r6, #0
1:
    and r4, r6, #7
    mov r5, r6, lsr #3
    mov r7, r4, lsl #21         @ red = (x * 32) << 16
    orr r7, r7, r5, lsl #13     @ green = y * 32
    eor r8, r4, r5
    and r8, r8, #1
    rsb r8, r8, #0
    and r8, r8, #255            @ blue checker = 0 or 255
    orr r7, r7, r8
    str r7, [r3], #4
    add r6, r6, #1
    cmp r6, #64
    blt 1b

    mov r1, #1
    str r1, [r0, #0x10]         @ synthetic FRAME_COMMIT
2:
    b 2b
