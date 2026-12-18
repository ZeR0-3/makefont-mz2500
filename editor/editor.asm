; MZ-2500 glyph editor prototype (Z80, 2500 mode, text layer + PCG)
; Load at 8000h (RAM bank 4), entry 8000h. Glyph buffer at 9000h:
;   +0 count, +1 flags (bit0: 1 = use buffer as-is, 0 = load slots from kanji ROM;
;     bit1: host request pending - editor clears it, selects slot 0, redraws;
;     bit2: with bit1, reload all slot glyphs from kanji ROM first)
;   +2 slots: 8 x (ku, ten, glyph 32 bytes left-half-then-right-half)
; Display: 80x25 text, 16-line cells. PCG set 1 (bank 39h +800h).
;   code 00h = full block, 02h = centre dot, 10h/12h = preview halves,
;   40h.. = ASCII labels copied from kanji ROM ANK area at startup.
; Kanji ROM read: port CFh = 80h|block, bank 39h window at E000h (2KB).

BUF     equ 9000h
VAR     equ 8F00h
CURX    equ VAR+0
CURY    equ VAR+1
SLOT    equ VAR+2
PREVKEY equ VAR+3
TMP     equ VAR+4
TMP2    equ VAR+5
MODE    equ VAR+6               ; 0=edit 1=picker
PKU     equ VAR+7
PTEN    equ VAR+8
PTMP    equ VAR+9               ; picker loop ten
PROW    equ VAR+10
PCOL    equ VAR+11
PT2     equ VAR+12
PCODE   equ VAR+13

        org 8000h
start:
        di
        ld sp,9F00h
        ; map TVRAM (bank 38h) at C000h, PCG (bank 39h) at E000h
        ld a,6
        out (0B4h),a
        ld a,38h
        out (0B5h),a
        ld a,7
        out (0B4h),a
        ld a,39h
        out (0B5h),a
        ld a,30h                ; PIO-A: text80 + key row select
        out (0E8h),a
        xor a                   ; F7h bit0=0: 16-line cells
        out (0F7h),a
        xor a                   ; CRTC reg00 bit1: opaque black text bg
        out (0F4h),a
        ld a,02h
        out (0F5h),a
        call pcg_init
        call labels_init
        ; load slots from ROM unless host injected them (flags bit0)
        ld a,(BUF+1)
        and 1
        call z,load_slots
skip_load:
        xor a
        ld (CURX),a
        ld (CURY),a
        ld (SLOT),a
        ld (PREVKEY),a
        ld (MODE),a
        call draw_all
main:
        ld a,(BUF+1)            ; host request? (bit1)
        and 2
        jr nz,host_req
        call scan_key           ; A = key code or 0
        ld b,a
        ld a,(PREVKEY)
        cp b
        jr z,main               ; held / no change
        ld a,b
        ld (PREVKEY),a
        or a
        jr z,main
        call handle_key
        call draw_all
        jr main

; host set new slots: clear request bits, optionally reload glyphs
; from kanji ROM (bit2), select slot 0, redraw
host_req:
        ld a,(BUF+1)
        ld b,a
        and 0F9h                ; clear bit1+bit2
        ld (BUF+1),a
        ld a,b
        and 4
        call nz,load_slots
        xor a
        ld (SLOT),a
        ld (CURX),a
        ld (CURY),a
        ld (PREVKEY),a
        ld (MODE),a
        call draw_all
        jr main

; load_slots: fill every slot glyph from kanji ROM by its ku/ten
load_slots:
        ld a,(BUF)
        or a
        ret z
        ld b,a
        ld c,0
load_loop:
        push bc
        ld a,c
        call slot_ptr           ; HL = slot
        ld a,(hl)               ; ku
        inc hl
        ld e,(hl)               ; ten
        inc hl
        ex de,hl                ; DE = glyph dst, L = ten
        call rom_glyph          ; A=ku, L=ten, DE=dst
        pop bc
        inc c
        djnz load_loop
        ret

; ---- key scan: returns code in A (0 = none) ----
; codes: 1 up 2 down 3 left 4 right 5 space 6 N 7 P 8 L 9 C 10 I
;        11 Q 12 A 13 W 14 S 15 TAB 16 ENTER 17 ESC
scan_key:
        ld a,33h                ; row 3: arrows + space + tab + enter
        out (0E8h),a
        in a,(0EAh)
        cpl
        ld b,a
        and 08h
        jp nz,k_up
        ld a,b
        and 10h
        jp nz,k_down
        ld a,b
        and 20h
        jp nz,k_left
        ld a,b
        and 40h
        jp nz,k_right
        ld a,b
        and 02h
        jp nz,k_space
        ld a,b
        and 01h
        jp nz,k_tab
        ld a,b
        and 04h
        jp nz,k_enter
        ; letters (measured): A=(4,1) C=(4,3) I=(5,1) L=(5,4) M=(5,5)
        ;   N=(5,6) P=(6,0) Q=(6,1) S=(6,3) W=(6,7)
        ld a,34h
        out (0E8h),a
        in a,(0EAh)
        cpl
        ld b,a
        and 02h
        jp nz,k_a
        ld a,b
        and 08h
        jp nz,k_c
        ld a,35h
        out (0E8h),a
        in a,(0EAh)
        cpl
        ld b,a
        and 02h
        jp nz,k_i
        ld a,b
        and 10h
        jp nz,k_l
        ld a,b
        and 20h
        jp nz,k_tab
        ld a,b
        and 40h
        jp nz,k_n
        ld a,36h
        out (0E8h),a
        in a,(0EAh)
        cpl
        ld b,a
        and 01h
        jp nz,k_p
        ld a,b
        and 02h
        jp nz,k_q
        ld a,b
        and 08h
        jp nz,k_s
        ld a,b
        and 80h
        jp nz,k_w
        ld a,3Ah                ; row 10: ESC=(10,5)
        out (0E8h),a
        in a,(0EAh)
        cpl
        and 20h
        jp nz,k_esc
        xor a
        ret
k_up:   ld a,1
        ret
k_down: ld a,2
        ret
k_left: ld a,3
        ret
k_right: ld a,4
        ret
k_space: ld a,5
        ret
k_n:    ld a,6
        ret
k_p:    ld a,7
        ret
k_l:    ld a,8
        ret
k_c:    ld a,9
        ret
k_i:    ld a,10
        ret
k_q:    ld a,11
        ret
k_a:    ld a,12
        ret
k_w:    ld a,13
        ret
k_s:    ld a,14
        ret
k_tab:  ld a,15
        ret
k_enter: ld a,16
        ret
k_esc:  ld a,17
        ret

handle_key:
        ld b,a
        ld a,(MODE)
        or a
        ld a,b
        jp nz,picker_key
        cp 15
        jp z,hk_picker
        cp 1
        jp z,hk_up
        cp 2
        jp z,hk_down
        cp 3
        jp z,hk_left
        cp 4
        jp z,hk_right
        cp 5
        jp z,hk_toggle
        cp 6
        jp z,hk_next
        cp 7
        jp z,hk_prev
        cp 8
        jp z,hk_reload
        cp 9
        jp z,hk_clear
        cp 10
        jp z,hk_invert
        cp 11
        jp z,hk_ku_inc
        cp 12
        jp z,hk_ku_dec
        cp 13
        jp z,hk_ten_inc
        cp 14
        jp z,hk_ten_dec
        ret
hk_up:
        ld a,(CURY)
        or a
        ret z
        dec a
        ld (CURY),a
        ret
hk_down:
        ld a,(CURY)
        cp 15
        ret z
        inc a
        ld (CURY),a
        ret
hk_left:
        ld a,(CURX)
        or a
        ret z
        dec a
        ld (CURX),a
        ret
hk_right:
        ld a,(CURX)
        cp 15
        ret z
        inc a
        ld (CURX),a
        ret
hk_toggle:
        call dot_addr           ; HL = byte, A = bit mask
        xor (hl)
        ld (hl),a
        ret
hk_next:
        ld a,(SLOT)
        inc a
        ld b,a
        ld a,(BUF)
        cp b
        ret z
        ld a,b
        ld (SLOT),a
        ret
hk_prev:
        ld a,(SLOT)
        or a
        ret z
        dec a
        ld (SLOT),a
        ret
hk_reload:
        ld a,(SLOT)
        call slot_ptr
        ld a,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ex de,hl
        jp rom_glyph
hk_clear:
        call glyph_ptr
        ld b,32
        xor a
hk_clear_loop:
        ld (hl),a
        inc hl
        djnz hk_clear_loop
        ret
hk_invert:
        call glyph_ptr
        ld b,32
hk_inv_loop:
        ld a,(hl)
        cpl
        ld (hl),a
        inc hl
        djnz hk_inv_loop
        ret
hk_ku_inc:
        ld a,(SLOT)
        call slot_ptr
        ld a,(hl)
        cp 90
        ret z
        inc a
        ld (hl),a
        jr hk_reload
hk_ku_dec:
        ld a,(SLOT)
        call slot_ptr
        ld a,(hl)
        cp 1
        ret z
        dec a
        ld (hl),a
        jr hk_reload
hk_ten_inc:
        ld a,(SLOT)
        call slot_ptr
        inc hl
        ld a,(hl)
        cp 94
        ret z
        inc a
        ld (hl),a
        jr hk_reload
hk_ten_dec:
        ld a,(SLOT)
        call slot_ptr
        inc hl
        ld a,(hl)
        cp 1
        ret z
        dec a
        ld (hl),a
        jr hk_reload
hk_picker:
        ld a,(SLOT)
        call slot_ptr
        ld a,(hl)
        ld (PKU),a
        inc hl
        ld a,(hl)
        ld (PTEN),a
        ld a,1
        ld (MODE),a
        ret

; ---- picker key handling (A = key code) ----
picker_key:
        cp 1
        jp z,pk_up
        cp 2
        jp z,pk_down
        cp 3
        jp z,pk_left
        cp 4
        jp z,pk_right
        cp 5
        jp z,pk_select
        cp 16
        jp z,pk_select
        cp 15
        jp z,pk_cancel
        cp 17
        jp z,pk_cancel
        cp 11
        jp z,pk_ku_inc
        cp 12
        jp z,pk_ku_dec
        ret
pk_cancel:
        xor a
        ld (MODE),a
        ret
pk_select:
        ld a,(SLOT)
        call slot_ptr
        ld a,(PKU)
        ld (hl),a
        inc hl
        ld a,(PTEN)
        ld (hl),a
        xor a
        ld (MODE),a
        jp hk_reload
pk_left:
        ld a,(PTEN)
        cp 1
        ret z
        dec a
        ld (PTEN),a
        ret
pk_right:
        ld a,(PTEN)
        cp 94
        ret z
        inc a
        ld (PTEN),a
        ret
pk_up:
        ld a,(PTEN)
        cp 27
        ret c
        sub 26
        ld (PTEN),a
        ret
pk_down:
        ld a,(PTEN)
        cp 69
        ret nc
        add a,26
        ld (PTEN),a
        ret
pk_ku_inc:
        ld a,(PKU)
        cp 90
        ret z
        inc a
        ld (PKU),a
        ret
pk_ku_dec:
        ld a,(PKU)
        cp 1
        ret z
        dec a
        ld (PKU),a
        ret

; ---- helpers ----
; slot_ptr: A=slot -> HL = BUF+2+slot*34
slot_ptr:
        ld hl,BUF+2
        or a
        ret z
        ld b,a
        ld de,34
slot_ptr_loop:
        add hl,de
        djnz slot_ptr_loop
        ret
; glyph_ptr: HL = current slot glyph
glyph_ptr:
        ld a,(SLOT)
        call slot_ptr
        inc hl
        inc hl
        ret
; dot_addr: HL = byte holding cursor dot, A = bit mask
dot_addr:
        call glyph_ptr
        ld a,(CURX)
        and 8
        jr z,dot_left
        ld de,16
        add hl,de
dot_left:
        ld a,(CURY)
        ld e,a
        ld d,0
        add hl,de
        ld a,(CURX)
        and 7
        ld b,a
        ld a,80h
        inc b
dot_mask_loop:
        dec b
        jr z,dot_mask_done
        srl a
        jr dot_mask_loop
dot_mask_done:
        ret

; rom_glyph: A=ku, L=ten, DE=dst(32B). Reads kanji ROM via CFh window.
; offset: ku<=8 ((ku-1)*96+ten)*32 ; ku<=47 8000h+((ku-16)*96+ten)*32
;         else 20000h+((ku-48)*96+ten)*32
rom_glyph:
        push de
        call rom_index          ; HL = index
        jp rg_window
; rom_index: A=ku, L=ten -> HL = glyph index (offset/32)
rom_index:
        ld (TMP),a              ; ku
        ld a,l
        ld (TMP2),a             ; ten
        ld a,(TMP)
        cp 9
        jr c,rg_nonkanji
        cp 48
        jr c,rg_l1
        sub 48
        ld h,a
        ld bc,1000h         ; base index (offset/32) high part handled below
        jr rg_calc
rg_nonkanji:
        dec a
        ld h,a
        ld bc,0
        jr rg_calc
rg_l1:
        sub 16
        ld h,a
        ld bc,400h
rg_calc:
        ; index = BC + H*96 + ten ; offset = index*32
        ld a,h
        ld h,0
        ld l,a
        push bc
        ld bc,96
        ld d,h
        ld e,l
        ; HL = H*96 via repeated add (H<=42)
        ld a,l
        or a
        jr z,rg_mul_done
        ld b,a
        ld hl,0
rg_mul_loop:
        ld de,96
        add hl,de
        djnz rg_mul_loop
rg_mul_done:
        pop bc
        add hl,bc
        ld a,(TMP2)
        ld e,a
        ld d,0
        add hl,de               ; HL = index
        ret
rg_window:
        ; offset = HL*32 ; block = offset>>11 = HL>>6 ; win = (HL&63)*32
        ld a,h
        sla a
        sla a                   ; block = (H<<2)|(L>>6)
        ld b,a
        ld a,l
        srl a
        srl a
        srl a
        srl a
        srl a
        srl a
        or b
        or 80h
        out (0CFh),a
        ld a,l
        and 63
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl               ; HL = (index&63)*32
        ld de,0E000h
        add hl,de               ; HL = window src
        pop de                  ; DE = dst
        ld bc,32
        ldir
        xor a
        out (0CFh),a            ; window off (PCG0 visible to CPU again)
        ret

; pcg_init: define block/dot glyphs in PCG set 1 (E800h)
pcg_init:
        ld hl,0E800h
        ld b,16
        ld a,0FFh
pcg_full:
        ld (hl),a
        inc hl
        djnz pcg_full
        ; code 02h at +16: centre dot rows 7-8
        ld b,16
        xor a
pcg_dot_clr:
        ld (hl),a
        inc hl
        djnz pcg_dot_clr
        ld hl,0E800h+16+7
        ld (hl),18h
        inc hl
        ld (hl),18h
        ret

; labels_init: copy ASCII 20h-5Fh ANK 16-line glyphs from kanji ROM
; (offset 6000h+code*32, first 16 bytes) into PCG set1 codes 40h..
labels_init:
        ld c,20h                ; char code
lab_loop:
        ; ROM offset = 6000h + code*32 ; block = offset>>11 = 12 + code/64
        ld a,c
        srl a
        srl a
        srl a
        srl a
        srl a
        srl a
        add a,12
        or 80h
        out (0CFh),a
        ld a,c
        and 63
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,0E000h
        add hl,de               ; src
        ld a,c
        sub 20h
        add a,a
        add a,40h               ; pcg code = 40h + (char-20h)*2 (even codes)
        ld e,a
        ld d,0
        push hl                 ; save src
        ex de,hl
        add hl,hl
        add hl,hl
        add hl,hl               ; code*8
        ld de,0E800h
        add hl,de
        ex de,hl                ; DE = pcg dst
        pop hl                  ; HL = src
        ld b,16
lab_copy:
        ld a,(hl)
        ld (de),a
        inc hl
        inc de
        djnz lab_copy
        inc c
        ld a,c
        cp 60h
        jr nz,lab_loop
        xor a
        out (0CFh),a
        ret

; ---- drawing ----
; cell_addr: B=row C=col -> HL = TVRAM code addr (C000h + row*80 + col)
cell_addr:
        ld hl,0C000h
        ld a,b
        or a
        jr z,cell_col
        ld de,80
cell_row_loop:
        add hl,de
        djnz cell_row_loop
cell_col:
        ld e,c
        ld d,0
        add hl,de
        ret

draw_all:
        ld a,(MODE)
        or a
        jp nz,draw_picker
        call draw_clear
        call draw_title
        call draw_grid
        call draw_preview
        call draw_status
        ret

draw_clear:
        ld hl,0C000h
        ld de,0C001h
        ld bc,07FFh
        ld (hl),20h+20h         ; space label code 40h+(20h-20h)=40h... use 40h
        ld (hl),40h
        ldir
        ld hl,0C800h
        ld de,0C801h
        ld bc,07FFh
        ld (hl),17h             ; attr: PCG set1, colour 7
        ldir
        ld hl,0D000h
        ld de,0D001h
        ld bc,07FFh
        ld (hl),0
        ldir
        ret

; print_str: HL=string(0-term ASCII), B=row, C=col
print_str:
        push hl
        call cell_addr
        pop de                  ; DE = string, HL = tvram
print_loop:
        ld a,(de)
        or a
        ret z
        sub 20h
        add a,a
        add a,40h
        ld (hl),a
        inc hl
        inc de
        jr print_loop

draw_title:
        ld hl,str_title
        ld b,0
        ld c,2
        call print_str
        ld hl,str_help1
        ld b,20
        ld c,2
        call print_str
        ld hl,str_help2
        ld b,21
        ld c,2
        call print_str
        ret

draw_grid:
        ld b,0                  ; y
grid_y:
        ld c,0                  ; x
grid_x:
        push bc
        ; dot value
        call glyph_ptr
        ld a,c
        and 8
        jr z,grid_left
        ld de,16
        add hl,de
grid_left:
        ld e,b
        ld d,0
        add hl,de
        ld a,(hl)
        ld (TMP),a
        ld a,c
        and 7
        ld b,a
        ld a,80h
        inc b
grid_mask:
        dec b
        jr z,grid_mask_done
        srl a
        jr grid_mask
grid_mask_done:
        ld b,a
        ld a,(TMP)
        and b
        pop bc
        push bc
        ; cell at row=2+y col=2+x
        ld a,b
        add a,2
        ld b,a
        ld a,c
        add a,2
        ld c,a
        call cell_addr
        pop bc
        ; A still holds dot test? cell_addr clobbered A. recompute cheap:
        push bc
        push hl
        call glyph_ptr
        ld a,c
        and 8
        jr z,grid_left2
        ld de,16
        add hl,de
grid_left2:
        ld e,b
        ld d,0
        add hl,de
        ld a,(hl)
        ld (TMP),a
        ld a,c
        and 7
        ld b,a
        ld a,80h
        inc b
grid_mask2:
        dec b
        jr z,grid_mask2_done
        srl a
        jr grid_mask2
grid_mask2_done:
        ld b,a
        ld a,(TMP)
        and b
        pop hl
        jr z,grid_off
        ld (hl),00h             ; full block
        jr grid_attr
grid_off:
        ld (hl),02h             ; centre dot
grid_attr:
        pop bc
        ; cursor? reverse attr at C800h offset
        push bc
        ld a,b
        add a,2
        ld b,a
        ld a,c
        add a,2
        ld c,a
        call cell_addr
        ld de,800h
        add hl,de
        pop bc
        ld a,(CURY)
        cp b
        jr nz,grid_next
        ld a,(CURX)
        cp c
        jr nz,grid_next
        ld (hl),57h             ; reverse + set1 + colour7
grid_next:
        inc c
        ld a,c
        cp 16
        jp nz,grid_x
        inc b
        ld a,b
        cp 16
        jp nz,grid_y
        ret

draw_preview:
        ; copy glyph halves into PCG codes 10h/12h
        call glyph_ptr
        ld de,0E800h+80h        ; code 10h * 8
        ld bc,16
        ldir
        ld de,0E800h+90h        ; code 12h * 8
        ld bc,16
        ldir
        ld hl,str_preview
        ld b,2
        ld c,22
        call print_str
        ld b,4
        ld c,22
        call cell_addr
        ld (hl),10h
        inc hl
        ld (hl),12h
        ; second preview row (same glyph, for visibility)
        ld b,6
        ld c,22
        call cell_addr
        ld (hl),10h
        inc hl
        ld (hl),12h
        ret

; print_num: A=value 0-99, B=row, C=col (two digits)
print_num:
        push bc
        ld b,0
print_num_tens:
        cp 10
        jr c,print_num_done
        sub 10
        inc b
        jr print_num_tens
print_num_done:
        ld (TMP),a              ; ones
        ld a,b
        add a,a
        add a,60h               ; '0' label code = 40h+(30h-20h)*2=60h
        ld (TMP2),a
        pop bc
        push bc
        call cell_addr
        ld a,(TMP2)
        ld (hl),a
        inc hl
        ld a,(TMP)
        add a,a
        add a,60h
        ld (hl),a
        pop bc
        ret

draw_status:
        ld hl,str_slot
        ld b,8
        ld c,22
        call print_str
        ld a,(SLOT)
        inc a
        ld b,8
        ld c,28
        call print_num
        ld hl,str_ku
        ld b,9
        ld c,22
        call print_str
        ld a,(SLOT)
        call slot_ptr
        ld a,(hl)
        ld b,9
        ld c,28
        call print_num
        ld hl,str_ten
        ld b,10
        ld c,22
        call print_str
        ld a,(SLOT)
        call slot_ptr
        inc hl
        ld a,(hl)
        ld b,10
        ld c,28
        call print_num
        ld hl,str_xy
        ld b,11
        ld c,22
        call print_str
        ld a,(CURX)
        ld b,11
        ld c,28
        call print_num
        ld a,(CURY)
        ld b,11
        ld c,31
        call print_num
        ret

; ---- picker drawing: one ku, ten 1-94, 26 per row ----
; glyphs come straight from kanji ROM: attr set0 + Text2 bit7,
; t2 = 80h | (offset>>11), code = (offset>>3)&0FFh, right half code+2
draw_picker:
        call draw_clear
        ld hl,str_picker
        ld b,0
        ld c,2
        call print_str
        ld hl,str_ku
        ld b,0
        ld c,20
        call print_str
        ld a,(PKU)
        ld b,0
        ld c,24
        call print_num
        ld hl,str_ten
        ld b,0
        ld c,28
        call print_str
        ld a,(PTEN)
        ld b,0
        ld c,34
        call print_num
        ld a,1
        ld (PTMP),a
        ld a,2
        ld (PROW),a
        ld a,1
        ld (PCOL),a
pk_loop:
        ld a,(PKU)
        ld a,(PTMP)
        ld l,a
        ld a,(PKU)
        call rom_index          ; HL = index
        ld a,h
        sla a
        sla a
        ld b,a
        ld a,l
        srl a
        srl a
        srl a
        srl a
        srl a
        srl a
        or b
        or 80h
        ld (PT2),a
        ld a,l
        and 63
        add a,a
        add a,a
        ld (PCODE),a
        ld a,(PROW)
        ld b,a
        ld a,(PCOL)
        ld c,a
        call cell_addr          ; HL = code plane
        ld a,(PCODE)
        ld (hl),a
        inc hl
        add a,2
        ld (hl),a
        dec hl
        ld de,800h
        add hl,de               ; attr plane
        ld a,(PTMP)
        ld b,a
        ld a,(PTEN)
        cp b
        ld a,07h
        jr nz,pk_attr
        ld a,47h                ; reverse = cursor
pk_attr:
        ld (hl),a
        inc hl
        ld (hl),a
        dec hl
        ld de,800h
        add hl,de               ; Text2 plane
        ld a,(PT2)
        ld (hl),a
        inc hl
        ld (hl),a
        ; advance ten / col / row
        ld a,(PTMP)
        inc a
        ld (PTMP),a
        cp 95
        jp z,pk_done
        ld a,(PCOL)
        add a,3
        ld (PCOL),a
        cp 79
        jp c,pk_loop
        ld a,1
        ld (PCOL),a
        ld a,(PROW)
        add a,2
        ld (PROW),a
        jp pk_loop
pk_done:
        ld hl,str_phelp1
        ld b,20
        ld c,2
        call print_str
        ld hl,str_phelp2
        ld b,21
        ld c,2
        call print_str
        ret

str_picker:  db "PICKER",0
str_phelp1:  db "ARROWS:MOVE ENTER/SPACE:SELECT M/ESC:BACK",0
str_phelp2:  db "Q/A:KU PREV/NEXT",0
str_title:   db "MZ-2500 GLYPH EDITOR",0
str_preview: db "PREVIEW",0
str_slot:    db "SLOT",0
str_ku:      db "KU",0
str_ten:     db "TEN",0
str_xy:      db "X Y",0
str_help1:   db "ARROWS:MOVE SPACE:TOGGLE N/P:SLOT L:RELOAD",0
str_help2:   db "Q/A:KU W/S:TEN C:CLEAR I:INVERT M:PICKER",0

        org BUF
        db 7                    ; count
        db 0                    ; flags: load from ROM
        db 20,33                ; kan
        ds 32,0
        db 27,90                ; ji
        ds 32,0
        db 4,2                  ; a
        ds 32,0
        db 5,2                  ; A
        ds 32,0
        db 38,92                ; nichi
        ds 32,0
        db 43,60                ; hon
        ds 32,0
        db 24,76                ; go
        ds 32,0
        db 1,1
        ds 32,0
