from w14_virtual import *
candidate=lab/'TX-EQ-limited.emulator.zip'
c,s,root=boot(candidate)
for target in [0,21,22,360,361,*range(362,373),373,65535]:
    c.reg_write(UC_ARM_REG_SP,0x20580000)
    c.reg_write(UC_ARM_REG_R0,target)
    c.emu_start(BASE+0xeb334,BASE+0xeb350,count=100)
    assert c.reg_read(UC_ARM_REG_R5)==(target if target<=360 or 362<=target<=372 else 0)
assert build_menu(c,0)==root
chosen=selected_screen(c,len(root)-1)
assert chosen==362
c.reg_write(UC_ARM_REG_SP,0x20580000)
c.reg_write(UC_ARM_REG_R0,chosen)
c.emu_start(BASE+0xec708,BASE+0xeb400,count=20000)
assert c.reg_read(UC_ARM_REG_PC)==BASE+0xeb400
assert struct.unpack('<H',c.mem_read(SCREEN_CONTEXT+10,2))[0]==362
print('Stock menu selection and transition retained TX EQ, all extended routes and invalid-ID boundaries passed')
