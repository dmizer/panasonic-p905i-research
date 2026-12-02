/* Polling USB/IP system guest. The test model delivers OUT bytes in EP8 and
 * observes the guest's XOR response in EP7; this is not stock firmware code. */
.syntax unified
.arm
.text
.global _start
_start:
poll:
    ldr r0, =0xdc14002c
    mov r1, #8
    str r1, [r0]
    ldr r2, =0xdc140048
    ldr r3, [r2]
    cmp r3, #0
    beq poll
    ldr r2, =0xdc140054
    ldr r6, [r2]
    mov r8, r6
    ldr r4, =0xa0003000
    ldr r5, =0xdc140080
read_out:
    ldrb r7, [r5]
    strb r7, [r4], #1
    subs r6, r6, #1
    bne read_out
    ldr r0, =0xdc140048
    mov r1, #0
    str r1, [r0]
    ldr r0, =0xdc14002c
    mov r1, #7
    str r1, [r0]
    ldr r4, =0xa0003000
    ldr r5, =0xdc14007c
    mov r6, r8
write_in:
    ldrb r7, [r4], #1
    eor r7, r7, #0x5a
    strb r7, [r5]
    subs r6, r6, #1
    bne write_in
    b poll
