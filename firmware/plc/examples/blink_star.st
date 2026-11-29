(* Blink the star (manual chapter 7, "Your first program").
   BTN1 short switches the accessory port on and off; the port also needs the
   user switch on (both buttons long).
   Compile with the S100 types:
       ironplcc compile firmware/plc/s100_io.st firmware/plc/examples/blink_star.st --output plcapp.iplc *)
PROGRAM main
  VAR
    proc_in  : S100_IN;
    proc_out : S100_OUT;
    blink    : TON;
    lit      : BOOL;
  END_VAR
  blink(IN := NOT blink.Q, PT := T#500ms);
  IF blink.Q THEN lit := NOT lit; END_IF;
  IF proc_in.BTN1_SHORT THEN
    proc_out.ANC_REQ := NOT proc_out.ANC_REQ;
  END_IF;
  IF lit THEN proc_out.PIX[16] := DWORD#16#FFC000;
  ELSE proc_out.PIX[16] := DWORD#0; END_IF;
  proc_out.PIX[26] := proc_out.PIX[16];
END_PROGRAM
