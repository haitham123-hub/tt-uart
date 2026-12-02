import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge

CPB = 16  # must match CLKS_PER_BIT in project.v

def tx_bit(dut):   return int(dut.uo_out.value) & 1
def busy_bit(dut): return (int(dut.uo_out.value) >> 1) & 1

async def reset(dut):
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)

async def send_and_capture(dut, byte):
    # put byte on tx_data, pulse tx_start for one cycle
    dut.uio_in.value = byte
    dut.ui_in.value = 0b10
    await RisingEdge(dut.clk)
    dut.ui_in.value = 0

    # wait for the start bit (falling edge)
    for _ in range(CPB * 4):
        await RisingEdge(dut.clk)
        if tx_bit(dut) == 0:
            break
    else:
        assert False, "no start bit"

    # go to the middle of the start bit and check it
    await ClockCycles(dut.clk, CPB // 2)
    assert tx_bit(dut) == 0, "start bit not low at mid-bit"

    # sample the 8 data bits at their middles, LSB first
    value = 0
    for i in range(8):
        await ClockCycles(dut.clk, CPB)
        value |= tx_bit(dut) << i

    # stop bit
    await ClockCycles(dut.clk, CPB)
    assert tx_bit(dut) == 1, "stop bit not high"
    return value

@cocotb.test()
async def test_tx(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await reset(dut)
    assert tx_bit(dut) == 1, "tx should idle high"

    for byte in [0x00, 0xFF, 0xA5, 0x3C, 0x01, 0x80]:
        got = await send_and_capture(dut, byte)
        assert got == byte, f"sent {byte:#04x}, got {got:#04x}"
        while busy_bit(dut):
            await RisingEdge(dut.clk)
        dut._log.info(f"OK {byte:#04x}")
        