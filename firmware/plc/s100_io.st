(* S100-Mini controller - PLC mode process image types.
   Source of truth: firmware/firmware_spec.md section 7 (7.4 inputs, 7.5 outputs, 7.6 types).

   Declare the images in the program as:
       proc_in  : S100_IN;
       proc_out : S100_OUT;

   Each field occupies one 8-byte slot, in declaration order. Do not remove or
   reorder fields: the reserved fields keep the later ones on their slot numbers.
   A program may drop fields from the end of a type to shrink its image. *)

TYPE
  S100_IN : STRUCT
    BTN1_SHORT : BOOL;                      (* slot 0: TRUE for one scan after a BTN1 short press *)
    BTN2_SHORT : BOOL;                      (* slot 1: TRUE for one scan after a BTN2 short press *)
    BOTH_SHORT : BOOL;                      (* slot 2: TRUE for one scan after a both-buttons short press *)
    ANC_ON     : BOOL;                      (* slot 3: ANC_EN high (board powered) *)
    BOARD      : SINT;                      (* slot 4: 1..4 ID1..ID4, 9 DEV, -1 no board, -2 invalid/changed *)
    PROFILE    : USINT;                     (* slot 5: active profile 1..4, 0 if none *)
    FAULTS     : WORD;                      (* slot 6: bit n-1 set while Fn is active *)
    ANC_MA     : UINT;                      (* slot 7: estimated ancillary current, mA *)
    AUX1       : BOOL;                      (* slot 8: AUX1 pin level *)
    AUX2       : BOOL;                      (* slot 9: AUX2 pin level *)
    AUX3       : BOOL;                      (* slot 10: AUX3 pin level *)
    AUX4       : BOOL;                      (* slot 11: AUX4 pin level *)
    AUX4_MV    : UINT;                      (* slot 12: AUX4 analogue, mV 0..3300 *)
    RES13      : DINT;                      (* slots 13..15: reserved, read as 0 *)
    RES14      : DINT;
    RES15      : DINT;
    UPTIME_S   : UDINT;                     (* slot 16: seconds since reset *)
    SCAN       : UDINT;                     (* slot 17: scan counter since entry *)
    FN         : USINT;                     (* slot 18: saved function number *)
    BRI        : USINT;                     (* slot 19: saved brightness 0..100 *)
    RES20      : DINT;                      (* slots 20..23: reserved, read as 0 *)
    RES21      : DINT;
    RES22      : DINT;
    RES23      : DINT;
    USB_IN     : ARRAY [0..7] OF DINT;      (* slots 24..31: written by PLC IN i v *)
  END_STRUCT;

  S100_OUT : STRUCT
    ANC_REQ    : BOOL;                      (* slot 0: request ANC_EN (AND user_on AND firmware rules) *)
    DSP_MODE   : USINT;                     (* slot 1: 0 firmware "PL", 1 DSP_NUM, 2 DSP_SEG *)
    DSP_NUM    : USINT;                     (* slot 2: number 0..99; above 99 shows "--" *)
    BRI        : USINT;                     (* slot 3: pixel brightness 1..100, 0 = saved brightness *)
    AUX1       : USINT;                     (* slot 4: 0 input, 1 drive low, 2 drive high (P3 only) *)
    AUX2       : USINT;                     (* slot 5 *)
    AUX3       : USINT;                     (* slot 6 *)
    AUX4       : USINT;                     (* slot 7 *)
    DATA       : UINT;                      (* slot 8: duty 0..1000 per mille (P3 only) *)
    DATA_HZ    : UINT;                      (* slot 9: PWM 100..20000 Hz, 0 = digital (P3 only) *)
    DSP_SEG    : WORD;                      (* slot 10: bits 0..7 digit 1, 8..15 digit 2, active high *)
    RES11      : DINT;                      (* slots 11..15: reserved, ignored *)
    RES12      : DINT;
    RES13      : DINT;
    RES14      : DINT;
    RES15      : DINT;
    PIX        : ARRAY [1..38] OF DWORD;    (* slots 16..53: tree pixel k = 16#00RRGGBB (P1 only) *)
    RES54      : DINT;                      (* slots 54..55: reserved, ignored *)
    RES55      : DINT;
    USB_OUT    : ARRAY [0..7] OF DINT;      (* slots 56..63: read by PLC OUT? *)
  END_STRUCT;
END_TYPE
