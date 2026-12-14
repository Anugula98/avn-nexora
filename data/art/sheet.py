import sys
from PIL import Image
d,w=sys.argv[1],int(sys.argv[2]); names=sys.argv[3:] or "3d-printers 3d-scanners filaments resins accessories spare-parts 3d-printing-services og-base".split()
o=Image.new('RGB',(w*4+24,(w+8)*((len(names)+3)//4)),'white')
for i,n in enumerate(names):
    m=Image.open(f'{d}/{n}.png').convert('RGB'); m=m.resize((w,int(w*m.height/m.width))); o.paste(m,((i%4)*(w+8),(i//4)*(w+8)))
o.save(f'{d}/sheet.png')
