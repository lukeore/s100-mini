(* Count BTN1 short presses on the display (DSP_MODE 1, 00..99).
   Compile with the S100 types:
       ironplcc compile firmware/plc/s100_io.st firmware/plc/examples/counter.st --output plcapp.iplc *)
PROGRAM main
  VAR
    proc_in  : S100_IN;
    proc_out : S100_OUT;
    count    : USINT;
  END_VAR
  IF proc_in.BTN1_SHORT THEN
    count := (count + 1) MOD 100;
  END_IF;
  proc_out.DSP_MODE := 1;
  proc_out.DSP_NUM  := count;
END_PROGRAM
