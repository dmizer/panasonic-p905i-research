/* Disposable bare-metal guest for the P905i USB MMIO regression. */
.syntax unified
.arm
.text
.global _start
_start:
    ldr r0, =0xdc14002c
    mov r1, #8
    str r1, [r0]
    ldr r2, =0xdc140054
    ldr r3, [r2]
    cmp r3, #3
    bne fail
    ldr r2, =0xdc140080
    ldrb r3, [r2]
    cmp r3, #0x11
    bne fail
    ldrb r3, [r2]
    cmp r3, #0x22
    bne fail
    ldrb r3, [r2]
    cmp r3, #0x33
    bne fail
    ldr r0, =0xdc140048
    mov r1, #0
    str r1, [r0]
    ldr r0, =0xdc14002c
    mov r1, #7
    str r1, [r0]
    ldr r2, =0xdc14007c
    mov r1, #0x5a
    strb r1, [r2]
    ldr r0, =0xdead0000
    ldr r1, [r0]
fail:
    ldr r0, =0xbad00000
    ldr r1, [r0]
