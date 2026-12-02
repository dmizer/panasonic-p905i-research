.syntax unified
.cpu arm1136jf-s
.arm
.global _start
_start:
    ldr r4, =0xd5110000
    ldr r5, =message
1:  ldrb r6, [r5], #1
    cmp r6, #0
    beq 2f
3:  ldr r7, [r4, #0x14]
    tst r7, #0x20
    beq 3b
    str r6, [r4]
    b 1b
2:  b 2b
message: .asciz "P905I UART GUEST OK\r\n"
