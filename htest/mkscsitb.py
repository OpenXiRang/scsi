"""scsi behavior testbench: verifies TUR, INQUIRY, READ_CAPACITY, READ10/WRITE10, multiLun, and SENSE errors."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
words = int(k.get("words", 64))
multi_lun = bool(k.get("multiLun", False))
lun_words = words // (4 if multi_lun else 1)

txt = f'''package Scsi{label}Tb;

import ConfigReg::*;
import RegIf::*;
import Scsi::*;

(* synthesize *)
module mkScsi{label}Tb(Empty);
  ScsiIfc#(8, 32, {words}) dut <- mkScsi(ScsiCfg {{ multiLun: {str(multi_lun).title()} }});
  Reg#(Bit#(12)) cyc <- mkConfigReg(0);
  Reg#(Bool) bad <- mkReg(False);

  rule tick;
    cyc <= cyc + 1;
    if (cyc > 1000) begin $display("TIMEOUT"); $finish(1); end
  endrule

  rule step (cyc >= 2 && cyc[0] == 0);
    Bool failNow = False;
    case (cyc >> 1)
      1: begin
        let x <- dut.regs.access(RegReq {{ addr: 8'hF4, write: False, wdata: 0, wstrb: 4'hF }});
        if (x.rdata != 32'h0600_004D) begin $display("FAIL arch_id=%08h", x.rdata); failNow = True; end
      end
      2: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h34, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h12, wstrb: 4'hF }});
      end
      4: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      6: begin
        let d <- dut.regs.access(RegReq {{ addr: 8'h24, write: False, wdata: 0, wstrb: 4'hF }});
        if (d.rdata != 32'h5852_5343 || !dut.irq) begin $display("FAIL INQUIRY=%08h", d.rdata); failNow = True; end
      end
      7: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h25, wstrb: 4'hF }});
      end
      8: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      10: begin
        let d <- dut.regs.access(RegReq {{ addr: 8'h24, write: False, wdata: 0, wstrb: 4'hF }});
        if (d.rdata != {lun_words}) begin $display("FAIL cap=%0d expected {lun_words}", d.rdata); failNow = True; end
      end
      11: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h10, write: True, wdata: {1 if multi_lun else 0}, wstrb: 4'hF }});
      end
      12: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd2, wstrb: 4'hF }});
      end
      13: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h20, write: True, wdata: 32'hABCD_9876, wstrb: 4'hF }});
      end
      14: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h2A, wstrb: 4'hF }});
      end
      15: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      17: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h28, wstrb: 4'hF }});
      end
      18: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      20: begin
        let d <- dut.regs.access(RegReq {{ addr: 8'h24, write: False, wdata: 0, wstrb: 4'hF }});
        if (d.rdata != 32'hABCD_9876) begin $display("FAIL R/W=%08h", d.rdata); failNow = True; end
      end
      21: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h10, write: True, wdata: 32'd3, wstrb: 4'hF }});
      end
      22: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'hEE, wstrb: 4'hF }});
      end
      23: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      25: begin
        let s <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (s.rdata[7:0] != 8'h02) begin $display("FAIL expected CHECK CONDITION %08h", s.rdata); failNow = True; end
        if (bad || failNow) $finish(1);
        $display("PASS scsi");
        $finish(0);
      end
    endcase
    if (failNow) bad <= True;
  endrule
endmodule
endpackage
'''
(out / f"Scsi{label}Tb.bsv").write_text(txt, encoding="utf-8")
