"""Interactive desktop front end for the emulated ARM screen."""
import tkinter as tk
from PIL import ImageTk, Image
import os
from bandwidth import Bandwidth, LOW, HIGH, ORDER
from tkinter import ttk
from test_native_panel import Panel,out,image

window=tk.Tk()
window.title('IC-705 TX EQ | ARM emulator')
panel=Panel(out/'desktop-eq.bin',slots=True)
view=tk.Label(window,borderwidth=0)
view.pack()
def enter():
    panel.open()
    nav.configure(text='EXIT',command=back)
    view.pack(before=nav)
    redraw()
def back():
    panel.back()
    view.pack_forget()
    nav.configure(text='SET  >  TX EQ',command=enter)
nav=tk.Button(window,text='EXIT',command=back)
nav.pack(fill='x')
panel.tbw=Bandwidth(out/'desktop-tbw.json')
panel.tbw.attach(panel)
controls=ttk.LabelFrame(window,text='SSB TX bandwidth (Hz)',padding=6)
controls.pack(fill='x')
preset=tk.StringVar(value=panel.tbw.active)
low=tk.IntVar()
high=tk.IntVar()
def refresh(event=None):
    panel.tbw.active=preset.get()
    lo,hi=panel.tbw.edges[preset.get()]
    low.set(lo)
    high.set(hi)
    controls.configure(text='SSB TX bandwidth  '+panel.tbw.caption(preset.get())+' Hz')
    if event:panel.tbw.save()
def update_edges(event):
    panel.tbw.set(preset.get(),low.get(),high.get())
    panel.tbw.save()
    refresh()
for title,var,choices,action in [('Preset',preset,ORDER,refresh),('Low',low,LOW,update_edges),('High',high,HIGH,update_edges)]:
    ttk.Label(controls,text=title).pack(side='left',padx=5)
    box=ttk.Combobox(controls,textvariable=var,values=choices,width=8,state='readonly',height=16)
    box.pack(side='left',expand=True)
    box.bind('<<ComboboxSelected>>',action)
refresh()
def redraw():
    panel.call('panel_draw')
    view.photo=ImageTk.PhotoImage(panel.frame)
    view.configure(image=view.photo)
def pointer(event,phase):
    view.focus_set()
    if panel.input(phase,event.x,event.y) and phase!=2:
        redraw()
def turn(delta):
    if not view.winfo_ismapped():return
    panel.turn(delta)
    redraw()
def close():
    panel.call('panel_close')
    window.destroy()
view.bind('<ButtonPress-1>',lambda e:pointer(e,0))
view.bind('<B1-Motion>',lambda e:pointer(e,1))
view.bind('<ButtonRelease-1>',lambda e:pointer(e,2))
view.bind('<MouseWheel>',lambda e:turn(1 if e.delta>0 else -1))
view.bind('<Up>',lambda e:turn(1))
view.bind('<Down>',lambda e:turn(-1))
window.protocol('WM_DELETE_WINDOW',close)
hint=tk.Label(window,text='Select a band for gain. Click Hz or Q to tune with the wheel or arrows.')
for widget in (view,nav,controls):
    widget.pack_forget()
splash=tk.Canvas(window,width=480,height=272,highlightthickness=0,borderwidth=0,bg='black')
splash.pack()
with Image.open(out.parent/'startup/IC-705/OpeningPicture/Outlaws.bmp') as picture:
    splash.photo=ImageTk.PhotoImage(picture)
splash.create_image(0,0,anchor='nw',image=splash.photo)
version=image[0x35ffec:0x35fff5].decode('ascii').split()[1].rstrip(':')
callsign=os.getenv('IC705_CALLSIGN','N6MUD').strip().upper()
splash.create_text(12,8,anchor='nw',text=callsign,font=('Segoe UI',-22 if len(callsign)<=6 else -14,'bold'),fill='#f5f3ef')
splash.create_text(468,11,anchor='ne',text='Ver. '+version,font=('Segoe UI',-15,'bold'),fill='#d3cfcc')
def finish_boot(event=None):
    window.after_cancel(timer)
    splash.destroy()
    view.pack()
    nav.pack(fill='x')
    controls.pack(fill='x')
    hint.pack()
    window.bind('<Escape>',lambda e:back() if view.winfo_ismapped() else close())
    view.focus_set()
    redraw()
timer=window.after(2500,finish_boot)
splash.bind('<ButtonPress-1>',finish_boot)
window.bind('<Escape>',finish_boot)
if __name__=='__main__':
    window.mainloop()
