/* Bounded USB/IP adapter worker. Reuse the stock EP0 and controller model. */
#define P905I_USB_BRIDGE
#include "ipl_usb_lab.c"

static unsigned descriptor_length(const uint8_t request[8])
{
    unsigned type = request[3], index = request[2];
    unsigned length = request[6] | (request[7] << 8);
    unsigned available = 0;
    if (type == 1 && index == 0)
        available = 18;
    if (type == 2 && index == 0)
        available = 206;
    if (type == 3 && index < 4) {
        const unsigned lengths[] = {4, 32, 22, 32};
        available = lengths[index];
    }
    return length < available ? length : available;
}

/* Input: op, length, optional bytes. Output: length, bytes. 0xff means stall. */
int main(void)
{
    init_lab();
    reset_usb();
    const uint8_t address[] = {0, 5, 7, 0, 0, 0, 0, 0};
    setup(address, 0);
    require(usb_regs[0] == 0x87, "stock bridge USB address differs");
    uint8_t pending[64];
    unsigned pending_count = 0;
    while (1) {
        int op = getchar();
        if (op == EOF)
            return 0;
        int length = getchar();
        require(length >= 0, "truncated bridge request");
        unsigned reply = 0xff;
        if (op == 0 && length == 8) {
            uint8_t request[8];
            require(fread(request, 1, 8, stdin) == 8, "truncated SETUP");
            if (request[0] == 0x80 && request[1] == 6 &&
                descriptor_length(request) != 0) {
                setup(request, descriptor_length(request));
                reply = in_count;
            } else if (!memcmp(request, (uint8_t[]){0, 9, 1, 0, 0, 0, 0, 0}, 8)) {
                setup(request, 0);
                require(BYTE_RAM(0x8024db31) == 1 && usb_regs[0x18 / 4] & BULK_OUT_PENDING,
                        "stock bridge SET_CONFIGURATION did not enable EP8");
                bulk_count = bulk_next = bulk_acknowledged = 0;
                pending_count = 0;
                reply = 0;
            } else if (!memcmp(request, (uint8_t[]){0x80, 8, 0, 0, 0, 0, 1, 0}, 8)) {
                /* Read modeled stock state without invoking an unverified handler. */
                in_bytes[0] = BYTE_RAM(0x8024db31);
                reply = 1;
            }
        } else if (op == 8 && length > 0 && (unsigned)length <= sizeof(bulk_fifo)) {
            require(fread(bulk_fifo, 1, length, stdin) == (unsigned)length,
                    "truncated bulk OUT");
            if (BYTE_RAM(0x8024db31) == 1 && pending_count == 0) {
                bulk_count = length;
                bulk_next = bulk_acknowledged = 0;
                usb_regs[0x08 / 4] |= BULK_OUT_PENDING;
                usb_write(0x2c, 4, 8, 0);
                uint8_t data[64];
                for (unsigned i = 0; i < (unsigned)length; i++)
                    data[i] = usb_read(0x80, 1, 0);
                usb_write(0x48, 4, 0, 0);
                usb_write(0x2c, 4, 7, 0);
                for (unsigned i = 0; i < (unsigned)length; i++)
                    usb_write(0x7c, 1, data[i] ^ 0x5a, 0);
                pending_count = in_count;
                memcpy(pending, in_bytes, pending_count);
                reply = 0;
            }
        } else if (op == 7 && pending_count && (unsigned)length >= pending_count) {
            reply = pending_count;
            memcpy(in_bytes, pending, reply);
            pending_count = 0;
        } else if (op != 7) {
            require(0, "unsupported bridge command");
        }
        putchar(reply);
        if (reply != 0xff && reply)
            require(fwrite(in_bytes, 1, reply, stdout) == reply, "bridge response failed");
        require(fflush(stdout) == 0, "bridge flush failed");
        in_count = 0;
    }
}
