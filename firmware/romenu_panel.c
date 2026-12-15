/* Small ARM extension to the existing menu; built with generated addresses. */
#include "romenu_addresses.h"
#include "romenu_theme.h"
typedef unsigned int u32;
typedef struct { int x,y,w,h; } Rect;
typedef struct { int kind; char name[300]; char tag[16]; int count; char path[600]; } Entry;
typedef struct { int count; unsigned char *colors; } Palette;
typedef struct {
 u32 format; Palette *palette;
 unsigned char bits,bytes,padding[2];
 u32 rmask,gmask,bmask,amask;
 unsigned char rloss,gloss,bloss,aloss,rshift,gshift,bshift,ashift;
} PixelFormat;
typedef struct { u32 flags; PixelFormat *format; int w,h,pitch; unsigned char *pixels; } Surface;
typedef struct { char path[600],label[128]; } Drive;
#define FN(name,type) ((type)(ADDR_##name))
#define GLOBAL(name,type) (*(type *)(ADDR_##name))
#define print FN(snprintf,int (*)(char*,unsigned,const char*,...))
#define native_text FN(text,void (*)(void*,const char*,u32,int,int,int,int))
static int detail_drawing,detail_slide_offset;
static void panel_text(void *font,const char *value,u32 color,int x,int y,int max,int center) {
 if(detail_drawing){x+=detail_slide_offset;int room=center?2*((1212-x)<(x-548)?1212-x:x-548):1212-x;if(room<=0)return;if(max<=0||max>room)max=room;}
 native_text(font,value,color,x,y,max,center);
}
#define text panel_text
#define equal FN(strcmp,int (*)(const char*,const char*))
#define WHITE 0xfff2f2f2u
#define MUTED 0xffb4a08au
static Drive drives[8];
static int initialized, ndrives, no_art, recent_level;
static char config_root[600], icons[10][600];
static void *textures[10];
static int icon_w[10],icon_h[10],loaded[10],config_loaded;
static char folder_cache[600];
static void *folder_texture;
static int folder_w,folder_h,folder_checked;
static unsigned divide(unsigned a,unsigned b) { unsigned q=0,r=0;int i;if(!b)return 0;for(i=31;i>=0;i--){r=(r<<1)|((a>>i)&1);if(r>=b){r-=b;q|=1u<<i;}}return q;}
static int length(const char *s) { int n=0; while(s[n])n++;return n; }
static __attribute__((noinline)) void copy(char *out,int cap,const char *in) {int i=0;while(in[i]&&i<cap-1){out[i]=in[i];i++;}if(in[i])while(i>0&&((unsigned char)in[i]&192)==128)i--;out[i]=0;}
static int read_file(const char *path,char *out,int cap) {
 int fd=FN(open,int (*)(const char*,int,...))(path,0);int n=0;
 if(fd>=0){n=FN(read,int (*)(int,void*,unsigned))(fd,out,cap-1);FN(close,int (*)(int))(fd);}
 if(n<0)n=0;out[n]=0;return n;
}
static int drive_index(const char *path) {int i;for(i=0;i<ndrives;i++)if(!equal(path,drives[i].path))return i;return -1;}
static void init(void) {
 char raw[8192],*p,*line,*tab;int i;
 if(initialized)return;initialized=1;
 read_file("/tmp/romenu-drives.tsv",raw,sizeof(raw));p=raw;
 while(*p&&ndrives<8){line=p;while(*p&&*p!='\n')p++;if(*p)*p++=0;tab=line;while(*tab&&*tab!='\t')tab++;if(!*tab)continue;*tab++=0;
  if(line[0]!='/')continue;copy(drives[ndrives].path,600,line);copy(drives[ndrives].label,128,tab);ndrives++;}
 for(i=0;i<10;i++){icons[i][0]=0;loaded[i]=0;}
}
static char *trim(char *s) {char *e;while(*s==' '||*s=='\t'||*s=='\r')s++;e=s+length(s);while(e>s&&(e[-1]==' '||e[-1]=='\t'||e[-1]=='\r'))*--e=0;return s;}
static int safe_icon(const char *s) {
 const char *p=s;int component=0;
 if(!*s||*s=='/'||length(s)>400)return 0;
 while(*p){if((unsigned char)*p<32||*p=='\\'||*p==':')return 0;
  if((p==s||p[-1]=='/')&&p[0]=='.'&&p[1]=='.'&&(p[2]=='/'||!p[2]))return 0;
  if(*p!='/')component=1;p++;}return component;
}
static void load_config(const char *root) {
 static const char *defaults[]={"cartridge","backup","usb","high_scores","high_scores_backup","high_scores_restore","atari2600","atari7800","high_scores_view","recent"};
 char path[700],raw[4096],*p,*line,*value;int section=-1,i,backup_section=0;
 if(config_loaded&&!equal(config_root,root))return;config_loaded=1;
 copy(config_root,sizeof(config_root),root);
 for(i=0;i<10;i++){
  if(textures[i])FN(SDL_DestroyTexture,void (*)(void*))(textures[i]);
  textures[i]=0;loaded[i]=0;
  print(icons[i],600,"/oem/vendor/bin/romenu-icon-%s.png",defaults[i]);
 }
 if(!*root)return;
 print(path,sizeof(path),"%s/atari-menu.ini",root);read_file(path,raw,sizeof(raw));p=raw;
 while(*p){line=p;while(*p&&*p!='\n')p++;if(*p)*p++=0;line=trim(line);
  if(!*line||*line=='#'||*line==';')continue;
  if(*line=='['){section=-1;for(i=0;i<10;i++){char heading[32];print(heading,sizeof(heading),"[%s]",defaults[i]);if(!equal(line,heading)){section=i;if(i==1)backup_section=1;}}if(!backup_section&&!equal(line,"[dump]"))section=1;continue;}
  if(section<0)continue;value=line;while(*value&&*value!='=')value++;if(!*value)continue;*value++=0;
  if(equal(trim(line),"icon"))continue;value=trim(value);
  if(!equal(value,"none")){icons[section][0]=0;continue;}
  if(safe_icon(value))print(icons[section],600,"%s/%s",root,value);
 }
}
/* Icons are alpha masks: preserve coverage, replace RGB with the primary color.
 * This applies only to menu symbols; ROM box art remains full color. */
static void tint_surface(Surface *surface,u32 color) {
 PixelFormat *format=surface->format;
 unsigned red=(color>>16)&255,green=(color>>8)&255,blue=color&255;
 int x,y,byte;
 if(!format)return;
 if(format->palette){Palette *palette=format->palette;
  if(!palette->colors||palette->count<1||palette->count>256)return;
  for(x=0;x<palette->count;x++){unsigned char *entry=palette->colors+x*4;
   entry[0]=red;entry[1]=green;entry[2]=blue;}
  return;
 }
 if(!format->amask||format->bytes<1||format->bytes>4||!surface->pixels||
    surface->w<1||surface->w>8192||surface->h<1||surface->h>8192||
    surface->pitch<surface->w*format->bytes)return;
 u32 rgbmask=format->rmask|format->gmask|format->bmask;
 u32 tint=(((red>>format->rloss)<<format->rshift)&format->rmask)|
          (((green>>format->gloss)<<format->gshift)&format->gmask)|
          (((blue>>format->bloss)<<format->bshift)&format->bmask);
 for(y=0;y<surface->h;y++){
  unsigned char *pixel=surface->pixels+y*surface->pitch;
  for(x=0;x<surface->w;x++,pixel+=format->bytes){u32 value=0;
   for(byte=0;byte<format->bytes;byte++)value|=(u32)pixel[byte]<<(byte*8);
   value=(value&~rgbmask)|tint;
   for(byte=0;byte<format->bytes;byte++)pixel[byte]=value>>(byte*8);
  }
 }
}
static void tint_menu_surface(Surface *surface) {tint_surface(surface,menu_primary_color());}
static const char *base_name(const char *path) {
 const char *name=path;while(*path){if(*path=='/'&&path[1])name=path+1;path++;}return name;
}
static void *folder_icon(void *renderer,const char *path) {
 static const char *extensions[]={"png","PNG","jpg","JPG","jpeg","JPEG"};
 char candidate[1216];int i,fd;
 if(!path||!*path||drive_index(path)>=0)return 0;
 if(folder_checked&&!equal(folder_cache,path))return folder_texture;
 if(folder_texture)FN(SDL_DestroyTexture,void (*)(void*))(folder_texture);
 folder_texture=0;folder_checked=1;copy(folder_cache,sizeof(folder_cache),path);
 const char *name=base_name(path);
 if(!*name||!equal(name,".")||!equal(name,".."))return 0;
 for(i=0;i<6;i++){
  print(candidate,sizeof(candidate),"%s/%s.%s",path,name,extensions[i]);
  fd=FN(open,int (*)(const char*,int,...))(candidate,0);
  if(fd<0)continue;
  FN(close,int (*)(int))(fd);
  Surface *surface=FN(IMG_Load,Surface* (*)(const char*))(candidate);
  if(!surface)continue;
  tint_menu_surface(surface);folder_w=surface->w;folder_h=surface->h;
  folder_texture=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,surface);
  FN(SDL_FreeSurface,void (*)(void*))(surface);
  if(folder_texture)break;
 }
 return folder_texture;
}
static void show_icon(void *renderer,void *texture,int width,int height) {
 if(!texture||width<1||height<1||width>8192||height>8192)return;
 int w=200,h=200;
 if(width>height)h=divide(200*height,width);else w=divide(200*width,height);
 Rect dest={1060-w/2,110+(200-h)/2,w,h};
 FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,texture,0,&dest);
}
static void caption(const char *s,int y,u32 color) {text(GLOBAL(fsm,void*),s,color,1060,y,320,1);}
#include "romenu_game_details.c"
#include "romenu_highscores_menu.c"
/* Position counters belong to browsers with actual directory/file entries,
 * not action menus, confirmations, result screens, or empty placeholders. */
static int menu_counter_visible(void) {
 Entry *entries=GLOBAL(ents,Entry*);int n=GLOBAL(ne,int),i;
 if(hs_level){
  for(i=0;i<n;i++){
   if((hs_level==3||hs_level==4)&&!FN(strncmp,int (*)(const char*,const char*,unsigned))(entries[i].path,"drive:",6))return 1;
   if(hs_level==5&&!FN(strncmp,int (*)(const char*,const char*,unsigned))(entries[i].path,"backup-",7))return 1;
   if((hs_level==8||hs_level==9)&&!equal(entries[i].tag,"SCORE"))return 1;
  }
  return 0;
 }
 if(recent_level){for(i=0;i<n;i++)if(entries[i].kind==3)return 1;return 0;}
 if(!equal((const char*)ADDR_cur,(const char*)ADDR_root))return 0;
 for(i=0;i<n;i++)if(entries[i].kind==0||entries[i].kind==4)return 0;
 for(i=0;i<n;i++)if(entries[i].kind==2||entries[i].kind==3)return 1;
 return 0;
}
/* Use the same primary color for the native menu's header/footer and symbols. */
void menu_color(void *renderer,int red,int green,int blue,int alpha) {
 if(red==151&&green==40&&blue==21){u32 primary=menu_primary_color();
  red=(primary>>16)&255;green=(primary>>8)&255;blue=primary&255;}
 FN(SDL_SetRenderDrawColor,int (*)(void*,int,int,int,int))(renderer,red,green,blue,alpha);
}
/* Called only at original draw() text call sites. No navigation data is changed. */
void menu_text(void *font,const char *value,u32 color,int x,int y,int max,int center) {
 char display[400];int i,j;
 if(recent_level&&y<70)value="Recently played";
 if(hs_level&&y<70)value=hs_title;
 if(hs_level&&y>=640)value=y<680?"UP/DOWN: Choose     FIRE: Select":"FIRE 2 / Hold SELECT: Back";
 init();
 game_observe();
 if(x==828&&y==606&&!menu_counter_visible())return;
 if(x>=60&&x<106&&y>=95&&y<=545){
  int index=GLOBAL(top,int)+divide(y-95,45);Entry *entries=GLOBAL(ents,Entry*);
  if(index>=0&&index<GLOBAL(ne,int)){
   Entry *entry=entries+index;void *icon=game_menu_texture(entry);
   if(!icon&&entry->kind==3)icon=game_console_texture(entry);
   if(icon){Rect dest={59,92+divide(y-95,45)*45+2,38,38};FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(GLOBAL(ren,void*),icon,0,&dest);return;}
  }
 }
 if(game_layout()&&x>=880&&y>=72&&y<650)return;
 if(x==190&&y>=95&&y<=545){
  Entry *entries=GLOBAL(ents,Entry*);int index=GLOBAL(top,int)+divide(y-95,45);
  if(index>=0&&index<GLOBAL(ne,int)){
   int has_icon=game_row_kind(entries+index)>=0||game_console_texture(entries+index)!=0;
   if(has_icon||game_layout()){x=has_icon?106:126;max=(game_layout()?game_panel().x-36:828)-x;}
   if(entries[index].kind==3){game_list_text(entries+index,font,color,x,y,max,index==GLOBAL(sel,int));return;}
   int selected=GLOBAL(sel,int);if(selected>=0&&selected<GLOBAL(ne,int)&&entries[selected].kind!=3)scroll_reset("");
  }
 }
 if(game_layout()&&x>=60&&x<106&&y>=95&&y<=545){font=GLOBAL(fsm,void*);max=60;}
 if(game_layout()&&x==828&&y==606)x=game_panel().x-36;
 if(game_backdrop_active()&&y>=72&&y<650&&color==0xff9b8d8du)color=WHITE;
 if(x==190&&y>=95&&y<=545){
  Entry *entries=GLOBAL(ents,Entry*);int index=GLOBAL(top,int)+divide(y-95,45);
  int selected=GLOBAL(sel,int);
  if(selected>=0&&selected<GLOBAL(ne,int)&&entries[selected].kind!=3)scroll_reset("");
  if(index>=0&&index<GLOBAL(ne,int)&&entries[index].kind==3){game_list_text(entries+index,font,color,x,y,max,index==selected);return;}
 }
 if(!equal(value,"No box art"))no_art=1;
 if(!equal(value,"Dump cartridge to USB"))value="Backup cartridge to USB";
 if(!equal(value,"Hold SELECT: Back      Choose cartridge play or dump"))
  value="Hold SELECT: Back      Choose cartridge play or backup";
 if(!FN(strncmp,int (*)(const char*,const char*,unsigned))(value,"USB GAMES",9)){
  int drive=drive_index((const char*)ADDR_cur);
  if(drive>=0){print(display,sizeof(display),"USB GAMES  /  %s",drives[drive].label);value=display;}
 }
 if(x==190||x==106||x==126){Entry *entries=GLOBAL(ents,Entry*);int n=GLOBAL(ne,int);
  for(i=0;i<n;i++){Entry *e=entries+i;if(e->kind!=2)continue;j=drive_index(e->path);if(j<0)continue;
   char old[400];print(old,sizeof(old),"%s  (%d)",e->name,e->count);
   if(!equal(old,value)){print(display,sizeof(display),"%s (%d games)",drives[j].label,e->count);value=display;break;}
  }
 }
 text(font,value,color,x,game_center_y(font,value,y),max,center);
}
/* Runs after the original drawing and before SDL presents the completed frame. */
void menu_present(void *renderer) {
 int selected=GLOBAL(sel,int),n=GLOBAL(ne,int),slot=-1,di=-1;char detail[128];
 Entry *entries=GLOBAL(ents,Entry*),*e;
 init();
 game_observe();
 if(selected<0||selected>=n)goto present;
 e=entries+selected;
 if(e->kind!=3)scroll_reset("");
 if((!equal(e->name,"Atari cartridge menu (original)")||!equal(e->name,"Play cartridge")))slot=0;
 else if(!equal(e->name,"Dump cartridge to USB")||!equal(e->name,"Backup cartridge to USB"))slot=1;
 else if(e->kind==2&&(di=drive_index(e->path))>=0)slot=2;
 if(!equal(e->path,"recent")||(recent_level&&!equal(e->path,"none")))slot=9;
 int score_slot=hs_slot(e);if(score_slot>=0)slot=score_slot;
 load_config(ndrives?drives[di>=0?di:0].path:"");
 if(e->kind==3&&game_settled()){game_load(renderer,e);game_expand();}
 Rect panel=game_panel();
 if(e->kind==3&&game_backdrop_active())game_veil(renderer,2,panel);
 else {
  FN(SDL_SetRenderDrawColor,int (*)(void*,int,int,int,int))(renderer,28,34,44,255);
  FN(SDL_RenderFillRect,int (*)(void*,const Rect*))(renderer,&panel);
 }
 if(e->kind==3){
  if(game_settled()){game_load(renderer,e);detail_waiting=0;}
  if(!game_rich_visible()||!game_has_ini||!game_checked||equal(game_path,e->path)||!game_images[1])game_preview_fallback(renderer,e);
  if(game_rich_visible()){game_details(renderer,e);if(game_content_complete())expansion_pending=0;}
  else game_cover_view(renderer,e);
  goto present;
 }
 if(game_settled())detail_waiting=0;
 if(game_layout()&&e->kind==1){game_back_view(renderer);goto present;}
 if(slot>=0&&icons[slot][0]){
  if(!loaded[slot]){loaded[slot]=1;Surface *surface=FN(IMG_Load,Surface* (*)(const char*))(icons[slot]);
   if(!surface){char fallback[128];const char *kinds[]={"cartridge","backup","usb","high_scores","high_scores_backup","high_scores_restore","atari2600","atari7800","high_scores_view","recent"};const char *kind=kinds[slot];
    print(fallback,sizeof(fallback),"/oem/vendor/bin/romenu-icon-%s.png",kind);
    if(equal(fallback,icons[slot]))surface=FN(IMG_Load,Surface* (*)(const char*))(fallback);
   }
   if(surface){tint_menu_surface(surface);icon_w[slot]=surface->w;icon_h[slot]=surface->h;textures[slot]=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,surface);FN(SDL_FreeSurface,void (*)(void*))(surface);}
  }
  show_icon(renderer,textures[slot],icon_w[slot],icon_h[slot]);
 } else if(slot<0){
  const char *path=e->kind==2?e->path:(e->kind==1||e->kind==3)?(const char*)ADDR_cur:0;
  void *texture=folder_icon(renderer,path);
  show_icon(renderer,texture,folder_w,folder_h);
 }
 if(slot==9&&recent_level){caption("No recently played games",342,WHITE);caption("Play a USB game to begin",392,MUTED);caption("Choose Back to return",436,WHITE);}
 else if(slot==9){caption("Recently played",342,WHITE);caption("Your ten most recent games",392,MUTED);caption("Press Fire to browse",436,WHITE);}
 else if(score_slot>=0){hs_details(e);}
 else if(e->kind==3){caption(e->name,342,WHITE);caption(e->tag,392,MUTED);caption("Artwork unavailable",436,MUTED);}
 else if(slot==0){caption("Play a cartridge",342,WHITE);caption("Use the inserted cartridge",392,MUTED);caption("Press Fire to open",436,WHITE);}
 else if(slot==1){caption("Back up your cartridge",342,WHITE);caption("Save a ROM backup to USB",392,MUTED);caption("Press Fire to back up",436,WHITE);}
 else if(e->kind==2){caption(di>=0?drives[di].label:e->name,342,WHITE);print(detail,sizeof(detail),"%d games available",e->count);caption(detail,392,MUTED);caption("Press Fire to browse",436,WHITE);}
 else {const char *current=(const char*)ADDR_cur;
  caption(*current?base_name(current):"Back to parent folder",342,WHITE);caption("Press Fire to go back",410,MUTED);}
 present: if(backdrop_pending&&backdrop_painted_amount==backdrop_target)backdrop_pending=0;no_art=0;FN(SDL_RenderPresent,void (*)(void*))(renderer);
}
