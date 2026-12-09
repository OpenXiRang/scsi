package Scsi;

import Vector::*;
import ConfigReg::*;
import RegIf::*;
import ScsiRegs::*;
import ScsiCdb::*;

typedef struct {
  Bool multiLun;
} ScsiCfg;

interface ScsiIfc#(numeric type aw, numeric type dw, numeric type words);
  interface RegIf#(aw, dw) regs;
  (* always_ready *) method Bool irq;
endinterface

module mkScsi#(ScsiCfg cfg)(ScsiIfc#(aw, dw, words))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 8, aw),
              Add#(_w0, 1, dw), Add#(_w1, 32, dw),
              Add#(_idx, TLog#(words), 32));

  ScsiRegsIfc#(aw, dw) r <- mkScsiRegs;

  Integer nWords = valueOf(words);
  Integer lunMax = cfg.multiLun ? 4 : 1;
  Integer lunWords = nWords / lunMax;
  Vector#(words, Reg#(Bit#(32))) disk <- replicateM(mkConfigReg(0));

  Reg#(Bit#(32)) stsR   <- mkConfigReg(0);
  Reg#(Bit#(32)) xlenR  <- mkConfigReg(0);
  Reg#(Bit#(32)) doutR  <- mkConfigReg(0);
  Reg#(Bit#(32)) senseR <- mkConfigReg(0);
  Reg#(Bit#(1))  irqR[2] <- mkCReg(2, 0);

  Reg#(Bool)     cmdPend[2] <- mkCReg(2, False);
  Reg#(Bit#(32)) cmdVal[2]  <- mkCReg(2, 0);

  (* no_implicit_conditions, fire_when_enabled *)
  rule drive_regs;
    Bit#(16) nw = fromInteger(nWords);
    Bit#(1) masked = irqR[0] & r.irq_en_en;
    r.arch_id_in(32'h0600_004D);
    r.cap_in({ 15'b0, pack(cfg.multiLun), nw });
    r.version_in(32'h0001_0000);
    r.status_in(stsR);
    r.xfer_len_in(xlenR);
    r.data_out_in(doutR);
    r.sense_in(senseR);
    r.irq_raw_in({ 31'b0, irqR[0] });
    r.irq_sts_in({ 31'b0, masked });
  endrule

  rule step_core (cmdPend[0]);
    cmdPend[0] <= False;
    if (cmdVal[0][1] == 1'b1) begin
      stsR   <= 0;
      xlenR  <= 0;
      senseR <= 0;
      irqR[0] <= 0;
    end else if (cmdVal[0][2] == 1'b1) begin
      stsR    <= 32'hC000_0008; // BUSY/ABORT
      irqR[0] <= 1;
    end else if (cmdVal[0][0] == 1'b1) begin
      Bit#(8) op = r.cdb0[7:0];
      Bit#(32) lun = r.target_lun;
      Bit#(32) lba = r.cdb1;
      if (lun >= fromInteger(lunMax)) begin
        stsR   <= 32'hC025_0502;
        senseR <= 32'h0000_2505;
        xlenR  <= 0;
      end else begin
        Bit#(32) gIdx = scsiGlobalIdx(lun, lba, lunWords);
        Bit#(TLog#(words)) idx = truncate(gIdx);
        Bool inBounds = scsiInBounds(lba, gIdx, lunWords, nWords);
        case (scsiDecodeOp(op))
          ScsiTur: begin stsR <= 32'h8000_0000; xlenR <= 0; end
          ScsiSense: begin doutR <= senseR; stsR <= 32'h8000_0000; xlenR <= 4; end
          ScsiInq: begin doutR <= 32'h5852_5343; stsR <= 32'h8000_0000; xlenR <= 36; end
          ScsiCap10: begin doutR <= fromInteger(lunWords); stsR <= 32'h8000_0000; xlenR <= 8; end
          ScsiRead10: begin
            if (inBounds) begin
              doutR <= disk[idx];
              stsR  <= 32'h8000_0000;
              xlenR <= 4;
            end else begin
              stsR   <= 32'hC021_0502;
              senseR <= 32'h0000_2105; // LBA out of range
              xlenR  <= 0;
            end
          end
          ScsiWrite10: begin
            if (inBounds) begin
              disk[idx] <= r.data_in;
              stsR  <= 32'h8000_0000;
              xlenR <= 4;
            end else begin
              stsR   <= 32'hC021_0502;
              senseR <= 32'h0000_2105;
              xlenR  <= 0;
            end
          end
          default: begin
            stsR   <= 32'hC020_0502;
            senseR <= 32'h0000_2005; // ILLEGAL REQUEST / INVALID OPCODE
            xlenR  <= 0;
          end
        endcase
      end
      irqR[0] <= 1;
    end
  endrule

  rule catch_sw;
    if (r.irq_clr_wr && r.irq_clr_wr_val[0] == 1'b1) irqR[1] <= 0;
    if (r.cmd_wr) begin
      cmdPend[1] <= True;
      cmdVal[1]  <= r.cmd_wr_val;
    end
  endrule

  interface regs = r.regs;
  method Bool irq = ((irqR[0] & r.irq_en_en) != 0);
endmodule

endpackage
