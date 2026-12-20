/* Original cartridge-screen personalized message and USB connection status. */
.syntax unified
.arm
.text
.global owner_label_hook
owner_label_hook:
    push {r4-r10, lr}
    sub sp, sp, #8
    ldr r4, [sp, #40]
    ldr r5, [sp, #44]
    str r4, [sp]
    str r5, [sp, #4]
    mov r6, r2
    mov r7, r3
    adr r8, firmware_label
    movw r9, #600
    .word 0xeb000000 | ((.Ldraw_label - . - 8) / 4)
    adr r8, patch_version_label
    movw r9, #620
    .word 0xeb000000 | ((.Ldraw_label - . - 8) / 4)
    adr r8, personalized_message
    ldrb r0, [r8]
    cmp r0, #0
    beq .Lusb_status
    movw r9, #560
    .word 0xeb000000 | ((.Ldraw_label - . - 8) / 4)
.Lusb_status:
    adr r8, no_device
    adr r0, external_device
    mov r1, #0
    ldr ip, =0x11e64
    blx ip
    cmp r0, #0
    adreq r8, device_connected
    adr r0, drive_device
    mov r1, #0
    ldr ip, =0x11e64
    blx ip
    cmp r0, #0
    adreq r8, drive_detected
    movw r9, #580
    .word 0xeb000000 | ((.Ldraw_label - . - 8) / 4)
    add sp, sp, #8
    pop {r4-r10, pc}
.Ldraw_label:
    push {r4, lr}
    sub sp, sp, #8
    mov r0, r6
    mov r1, r8
    mov r2, sp
    add r3, sp, #4
    ldr ip, =0x11f18
    blx ip
    ldr r4, [sp]
    str r8, [sp]
    str r5, [sp, #4]
    movw r0, #1180
    sub r0, r0, r4
    mov r1, r9
    mov r2, r6
    mov r3, r7
    ldr ip, =0x1abe8
    blx ip
    add sp, sp, #8
    pop {r4, pc}
.balign 4
personalized_message:
    .space 64
.balign 4
patch_version_label:
    .space 64
.balign 4
firmware_label:
    .asciz "Firmware 2.0.1.7"
.balign 4
no_device:
    .asciz "USB: No device"
.balign 4
device_connected:
    .asciz "USB: Device connected"
.balign 4
drive_detected:
    .asciz "USB: Drive detected"
.balign 4
external_device:
    .asciz "/sys/bus/usb/devices/1-1"
.balign 4
drive_device:
    .asciz "/sys/block/sda"
.balign 4
.ltorg
