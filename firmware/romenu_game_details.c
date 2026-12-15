#include "romenu_inline_icons.h"
/* Optional per-ROM companion directory. All paths used to launch games stay native. */
typedef struct {
 char title[300],year[32],genre[96],developer[96],publisher[96],players[32],rating[32],description[1536];
} GameInfo;
static GameInfo game_info;
static char game_path[600];
static int game_checked,game_has_ini;
static char cover_path[600];
static void *cover_texture;
static int cover_w,cover_h,cover_checked,cover_fallback_checked,cover_waiting;
static void *game_images[3],*native_art;
static int game_width[3],game_height[3],native_width,native_height;
static char title_values[12][300],title_directory[600];
static int title_indices[12],title_valid[12];
static int title_next;
static char scroll_path[600];
static u32 scroll_start;
static void *scroll_texture;
static int scroll_width,scroll_height;
static u32 scroll_frame;
static void *fade_veils[17];
static void *veil_texture[3],*filename_font,*filename_texture;
static int filename_font_checked;
static int mask_width[INLINE_ICON_COUNT],mask_height[INLINE_ICON_COUNT];
static void *rating_textures[3],*row_textures[INLINE_ICON_COUNT][3];
#define SELECTED_COLOR 0xff40acf5u
static void *console_texture[6];
static int console_checked[6],console_width[6],console_height[6];
#define FILENAME_COLOR 0xffa29486u
static void *description_textures[96];
static int description_widths[96],description_heights[96],description_count,description_ready,description_active;
static u32 description_start;
static void description_clear(void);
static void scroll_reset(const char *path);
/* Navigation never waits for intermediate selections to read/decode artwork. */
#define GAME_PAUSE_MS 1000u
#define COVER_PAUSE_MS 100u
static char detail_path[600],detail_directory[600];
static int detail_valid,detail_selected,detail_kind,detail_waiting,game_directory;
static u32 detail_changed,expansion_start;
static int expansion_started,expansion_pending;
#define GAME_EXPAND_MS 280u
#define GAME_CONTENT_MS 220u
#define BACKDROP_FADE_MS 200u
static unsigned backdrop_from,backdrop_target,backdrop_painted_amount;
static u32 backdrop_start;
static int backdrop_pending;
static unsigned backdrop_amount(void) {
 unsigned elapsed=FN(SDL_GetTicks,u32 (*)(void))()-backdrop_start;
 if(elapsed>=BACKDROP_FADE_MS)return backdrop_target;
 if(backdrop_target>=backdrop_from)return backdrop_from+divide((backdrop_target-backdrop_from)*elapsed,BACKDROP_FADE_MS);
 return backdrop_from-divide((backdrop_from-backdrop_target)*elapsed,BACKDROP_FADE_MS);
}
static void backdrop_fade_to(unsigned target) {
 if(target==backdrop_target)return;
 backdrop_from=backdrop_amount();backdrop_target=target;backdrop_start=FN(SDL_GetTicks,u32 (*)(void))();backdrop_pending=1;
}
static void game_observe(void) {
 int selected=GLOBAL(sel,int),n=GLOBAL(ne,int);Entry *entries=GLOBAL(ents,Entry*);
 const char *path=selected>=0&&selected<n?entries[selected].path:"";
 int kind=selected>=0&&selected<n?entries[selected].kind:-1;
 if(!detail_valid||selected!=detail_selected||kind!=detail_kind||equal(detail_path,path)||equal(detail_directory,(const char*)ADDR_cur)){
  backdrop_fade_to(0);game_directory=0;for(int i=0;i<n;i++)if(entries[i].kind==3){game_directory=1;break;}
  scroll_reset(path);detail_valid=1;detail_selected=selected;detail_kind=kind;
  copy(detail_path,sizeof(detail_path),path);copy(detail_directory,sizeof(detail_directory),(const char*)ADDR_cur);
  detail_changed=FN(SDL_GetTicks,u32 (*)(void))();detail_waiting=1;expansion_started=0;expansion_pending=0;cover_waiting=kind==3;description_active=0;description_start=detail_changed+GAME_PAUSE_MS;
 }
}
static int game_layout(void) {return game_directory||detail_kind==3;}
static int game_settled(void) {return (u32)(FN(SDL_GetTicks,u32 (*)(void))()-detail_changed)>=GAME_PAUSE_MS;}
static void game_navigation(void) {backdrop_fade_to(0);detail_changed=FN(SDL_GetTicks,u32 (*)(void))();detail_waiting=1;expansion_started=0;expansion_pending=0;description_active=0;description_start=detail_changed+GAME_PAUSE_MS;}
static int game_rich_ready(void) {return detail_kind==3&&game_settled()&&game_checked&&game_has_ini&&!equal(game_path,detail_path);}
static void game_expand(void) {
 if(game_rich_ready()&&!expansion_started){expansion_started=1;expansion_pending=1;expansion_start=FN(SDL_GetTicks,u32 (*)(void))();description_start=expansion_start+GAME_EXPAND_MS+GAME_CONTENT_MS;}
}
static int game_expanding(void) {return game_rich_ready()&&expansion_started&&(u32)(FN(SDL_GetTicks,u32 (*)(void))()-expansion_start)<GAME_EXPAND_MS;}
static int game_rich_visible(void) {return game_rich_ready()&&expansion_started&&!game_expanding();}
static int game_content_complete(void) {return game_rich_visible()&&(u32)(FN(SDL_GetTicks,u32 (*)(void))()-expansion_start)>=GAME_EXPAND_MS+GAME_CONTENT_MS;}
static int game_content_offset(void) {
 unsigned elapsed=FN(SDL_GetTicks,u32 (*)(void))()-expansion_start;
 if(elapsed>=GAME_EXPAND_MS+GAME_CONTENT_MS)return 0;
 if(elapsed<GAME_EXPAND_MS)return 664;
 unsigned t=divide((elapsed-GAME_EXPAND_MS)*1024,GAME_CONTENT_MS),ease=divide(divide(t*t,1024)*(3072-2*t),1024);
 return divide(664*(1024-ease),1024);
}
static Rect game_panel(void) {
 int width=game_layout()&&detail_kind!=1?720:360;
 if(detail_kind==3){
  width=360;
  if(game_rich_ready()&&expansion_started){
   unsigned elapsed=FN(SDL_GetTicks,u32 (*)(void))()-expansion_start;
   if(elapsed>=GAME_EXPAND_MS)width=720;
   else {unsigned t=divide(elapsed*1024,GAME_EXPAND_MS),ease=divide(divide(t*t,1024)*(3072-2*t),1024);width+=divide(360*ease,1024);}
  }
 }
 Rect panel={1240-width,80,width,game_layout()?564:528};return panel;
}
void menu_draw(void);

void menu_delay(u32 milliseconds) {
 FN(SDL_Delay,void (*)(u32))(milliseconds);
 game_observe();
 if(scroll_texture||description_active||expansion_pending||backdrop_pending||(detail_waiting&&game_settled())||(cover_waiting&&(u32)(FN(SDL_GetTicks,u32 (*)(void))()-detail_changed)>=COVER_PAUSE_MS)){u32 now=FN(SDL_GetTicks,u32 (*)(void))();
  if((u32)(now-scroll_frame)>=33){scroll_frame=now;menu_draw();}
 }
}

static int assets_name(const char *name) {
 int n=length(name);return n>=7&&!equal(name+n-7,".assets");
}
/* Filter before scan() descends, so metadata contents cannot become games or counts.
 * ARM Linux dirent uses d_type at byte 10 and d_name at byte 11 in this binary. */
void *menu_readdir(void *directory) {
 unsigned char *entry;
 do {entry=FN(readdir,void* (*)(void*))(directory);}
 while(entry&&assets_name((char*)entry+11));
 return entry;
}
static int game_read(const char *rom,GameInfo *info) {
 char path[640],raw[4096],*p,*line,*value;int n;
 FN(memset,void* (*)(void*,int,unsigned))(info,0,sizeof(*info));
 n=print(path,sizeof(path),"%s.assets/metadata.ini",rom);
 if(n<0||n>=(int)sizeof(path))return 0;
 int fd=FN(open,int (*)(const char*,int,...))(path,0);if(fd<0)return 0;
 n=FN(read,int (*)(int,void*,unsigned))(fd,raw,sizeof(raw)-1);FN(close,int (*)(int))(fd);
 if(n<0)return 0;raw[n]=0;p=raw;
 /* A truncated final line is ignored, rather than treated as a complete field. */
 if(length(raw)==sizeof(raw)-1){n=length(raw);while(n&&raw[n-1]!='\n')raw[--n]=0;}
 while(*p){line=p;while(*p&&*p!='\n')p++;if(*p)*p++=0;line=trim(line);
  if(!*line||*line=='#'||*line==';'||*line=='[')continue;
  value=line;while(*value&&*value!='=')value++;if(!*value)continue;*value++=0;line=trim(line);value=trim(value);
  /* Keep values single-line and never interpret metadata as code or paths. */
  for(char *q=value;*q;q++)if((unsigned char)*q<32)*q=' ';
#define FIELD(key) if(!equal(line,#key))copy(info->key,sizeof(info->key),value)
  FIELD(title);else FIELD(year);else FIELD(genre);else FIELD(developer);else FIELD(publisher);
  else FIELD(players);else FIELD(rating);else FIELD(description);
#undef FIELD
 }
 return 1;
}
static const char *game_title(Entry *e) {
 int i,index=e-GLOBAL(ents,Entry*);GameInfo info;
 if(equal(title_directory,(const char*)ADDR_cur)){
  copy(title_directory,sizeof(title_directory),(const char*)ADDR_cur);
  for(i=0;i<12;i++)title_valid[i]=0;
 }
 for(i=0;i<12;i++)if(title_valid[i]&&title_indices[i]==index)return title_values[i][0]?title_values[i]:e->name;
 if(game_checked&&!equal(game_path,e->path))return game_info.title[0]?game_info.title:e->name;
 if(!game_settled())return e->name;
 i=title_next++;if(title_next==12)title_next=0;
 title_indices[i]=index;title_valid[i]=1;game_read(e->path,&info);copy(title_values[i],300,info.title);
 return title_values[i][0]?title_values[i]:e->name;
}
/* Full-screen aspect fill; translucent chrome is composited separately. */
static Rect game_crop(int w,int h) {
 Rect src={0,0,w,h};
 if(w*720>h*1280){src.w=divide(h*1280,720);if(src.w<1)src.w=1;src.x=(w-src.w)/2;}
 else {src.h=divide(w*720,1280);if(src.h<1)src.h=1;src.y=(h-src.h)/2;}
 return src;
}
/* Cache a readable navy gradient; translucent UI veils remain separate. */
static void game_shade(Surface *s) {
 PixelFormat *f=s->format;int x,y,b;
 if(!f)return;
 if(f->palette){Palette *p=f->palette;if(!p->colors||p->count<1||p->count>256)return;
  for(x=0;x<p->count;x++)for(b=0;b<3;b++)p->colors[x*4+b]=(p->colors[x*4+b]*36+(b==0?28:b==1?34:44)*220)>>8;
  return;
 }
 if(!s->pixels||f->bytes<1||f->bytes>4||s->pitch<s->w*f->bytes)return;
 for(y=0;y<s->h;y++){
  unsigned row_weight=72-divide(y*54,s->h>1?s->h-1:1);
  Rect crop=game_crop(s->w,s->h);
  if(y>=crop.y+(int)divide(crop.h*650,720)&&y<crop.y+crop.h)row_weight=72;
  unsigned char *p=s->pixels+y*s->pitch;
  for(x=0;x<s->w;x++,p+=f->bytes){u32 v=0,r,g,blue;
   unsigned weight=row_weight;
   for(b=0;b<f->bytes;b++)v|=(u32)p[b]<<(b*8);
   r=((((v&f->rmask)>>f->rshift)<<f->rloss)*weight+28*(256-weight))>>8;
   g=((((v&f->gmask)>>f->gshift)<<f->gloss)*weight+34*(256-weight))>>8;
   blue=((((v&f->bmask)>>f->bshift)<<f->bloss)*weight+44*(256-weight))>>8;
   v=(v&~(f->rmask|f->gmask|f->bmask))|((r>>f->rloss)<<f->rshift)|((g>>f->gloss)<<f->gshift)|((blue>>f->bloss)<<f->bshift);
   for(b=0;b<f->bytes;b++)p[b]=v>>(b*8);
  }
 }
}
static void *game_image(void *renderer,const char *rom,const char *kind,int *w,int *h) {
 static const char *extensions[]={"png","PNG","jpg","JPG","jpeg","JPEG"};
 char path[660];int i,fd,n;
 for(i=0;i<6;i++){
  n=print(path,sizeof(path),"%s.assets/%s.%s",rom,kind,extensions[i]);if(n<0||n>=(int)sizeof(path))continue;
  fd=FN(open,int (*)(const char*,int,...))(path,0);if(fd<0)continue;FN(close,int (*)(int))(fd);
  Surface *s=FN(IMG_Load,Surface* (*)(const char*))(path);if(!s)continue;
  void *texture=0;
  if(s->w>0&&s->h>0&&s->w<=8192&&s->h<=8192){*w=s->w;*h=s->h;if(!equal(kind,"background"))game_shade(s);texture=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,s);}
  FN(SDL_FreeSurface,void (*)(void*))(s);if(texture)return texture;
 }
 return 0;
}
/* Cover preview is independent of INI parsing and rich artwork. Prefer the
 * native small images/ cover cache; the companion cover is its fallback. */
static int game_preview_begin(Entry *e) {
 if(cover_checked&&!equal(cover_path,e->path)){cover_waiting=0;return 0;}
 if((u32)(FN(SDL_GetTicks,u32 (*)(void))()-detail_changed)<COVER_PAUSE_MS)return 0;
 if(cover_texture)FN(SDL_DestroyTexture,void (*)(void*))(cover_texture);
 cover_texture=0;native_art=0;cover_checked=1;cover_fallback_checked=0;cover_waiting=0;
 copy(cover_path,sizeof(cover_path),e->path);return 1;
}
static void game_preview_fallback(void *renderer,Entry *e) {
 game_preview_begin(e);
 if(!cover_checked||equal(cover_path,e->path)||native_art||cover_fallback_checked)return;
 cover_fallback_checked=1;cover_texture=game_image(renderer,e->path,"cover",&cover_w,&cover_h);
}
static void game_load(void *renderer,Entry *e) {
 if(game_checked&&!equal(game_path,e->path))return;
 description_clear();game_checked=1;copy(game_path,sizeof(game_path),e->path);game_has_ini=game_read(e->path,&game_info);
 for(int i=0;i<3;i++){if(game_images[i])FN(SDL_DestroyTexture,void (*)(void*))(game_images[i]);game_images[i]=0;}
 if(!game_has_ini)return;
 game_images[0]=game_image(renderer,e->path,"logo",game_width,game_height);
 game_images[1]=game_image(renderer,e->path,"screenshot",game_width+1,game_height+1);
 game_images[2]=game_image(renderer,e->path,"background",game_width+2,game_height+2);
}
static int game_backdrop_active(void) {
 return game_images[2]&&((game_rich_ready()&&expansion_started)||backdrop_amount()>0);
}
/* Wrap every native frame. Covers get a quick preview; only the richer stage
 * reads metadata, logos, screenshots and backgrounds after a full idle second. */
void menu_draw(void) {
 game_observe();
 int selected=GLOBAL(sel,int),n=GLOBAL(ne,int);Entry *entries=GLOBAL(ents,Entry*);
 if(selected>=0&&selected<n&&entries[selected].kind==3){
  int probe=game_preview_begin(entries+selected);
  GLOBAL(art_show,int)=probe?selected:-1;GLOBAL(art_due,int)=-1;
  if(game_settled()){game_load(GLOBAL(ren,void*),entries+selected);game_expand();}
 }
 backdrop_fade_to(game_rich_ready()&&expansion_started&&game_images[2]?255:0);
 backdrop_painted_amount=backdrop_amount();
 FN(draw,void (*)(void))();
}
static u32 game_muted(void) {return game_backdrop_active()?0xffd0c4b8u:MUTED;}
static void game_fade_overlay(void *renderer);
static void game_background(void *renderer) {
 backdrop_painted_amount=backdrop_amount();
 Rect src=game_crop(game_width[2],game_height[2]),dest={0,0,1280,720};
 FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,game_images[2],&src,&dest);
 game_fade_overlay(renderer);
}
/* SDL creates alpha-blended textures from an owned RGBA glyph surface. Fill
 * that tiny surface with a uniform tint, then reuse it for inexpensive veils.
 * No new dynamic imports or renderer blend-state changes are required. */
static void *game_solid_texture(void *renderer,u32 rgb,unsigned alpha) {
 void *texture=0;Surface *s=FN(TTF_RenderUTF8_Blended,Surface* (*)(void*,const char*,u32))(GLOBAL(fsm,void*),"|",WHITE);
 if(s){PixelFormat *f=s->format;
  if(f&&f->amask&&f->bytes==4&&s->pixels){
   u32 pixel=(((((rgb>>16)&255)>>f->rloss)<<f->rshift)&f->rmask)|
    (((((rgb>>8)&255)>>f->gloss)<<f->gshift)&f->gmask)|
    ((((rgb&255)>>f->bloss)<<f->bshift)&f->bmask)|(((alpha>>f->aloss)<<f->ashift)&f->amask);
   for(int y=0;y<s->h;y++)for(int x=0;x<s->w;x++){
    unsigned char *p=s->pixels+y*s->pitch+x*4;for(int b=0;b<4;b++)p[b]=pixel>>(b*8);
   }
   texture=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,s);
  }
  FN(SDL_FreeSurface,void (*)(void*))(s);
 }
 return texture;
}
static void game_fade_overlay(void *renderer) {
 unsigned amount=backdrop_painted_amount;if(amount==255)return;
 unsigned level=divide(255-amount+7,16);if(level>16)level=16;
 if(!level)return;unsigned alpha=level*16;if(alpha>255)alpha=255;
 if(!fade_veils[level])fade_veils[level]=game_solid_texture(renderer,0x0d0c11u,alpha);
 Rect screen={0,0,1280,720};
 if(fade_veils[level])FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,fade_veils[level],0,&screen);
 else {FN(SDL_SetRenderDrawColor,int (*)(void*,int,int,int,int))(renderer,13,12,17,255);FN(SDL_RenderFillRect,int (*)(void*,const Rect*))(renderer,&screen);}
}
static void game_veil(void *renderer,int kind,Rect rect) {
 if(!veil_texture[kind])veil_texture[kind]=game_solid_texture(renderer,kind==0?menu_primary_color():kind==1?0x2d2d3du:0x1c222cu,kind==0?160:kind==1?176:150);
 if(veil_texture[kind])FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,veil_texture[kind],0,&rect);
 else {FN(SDL_SetRenderDrawColor,int (*)(void*,int,int,int,int))(renderer,28,34,44,255);FN(SDL_RenderFillRect,int (*)(void*,const Rect*))(renderer,&rect);}
}
/* Paint behind native text; narrow only the game list, preserving other menus. */
int menu_fill(void *renderer,const Rect *rect) {
 int active=game_backdrop_active();Rect adjusted;
 if(rect&&game_layout()){
  if(rect->x==880)return 0;
  if(rect->x==40&&rect->w==800){adjusted=*rect;adjusted.w=game_panel().x-64;game_veil(renderer,1,adjusted);return 0;}
 }
 if((active||game_layout())&&rect&&rect->x==0&&(rect->y==0&&rect->h==72||rect->y==650)){game_veil(renderer,0,*rect);return 0;}
 int result=FN(SDL_RenderFillRect,int (*)(void*,const Rect*))(renderer,rect);
 if(active&&rect&&rect->x==0&&rect->y==0&&rect->w==1280&&rect->h==720)game_background(renderer);
 return result;
}
/* Translate a whole content card, clipping source pixels to the panel interior. */
static void detail_copy(void *renderer,void *texture,const Rect *source,const Rect *destination) {
 if(!detail_drawing){FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,texture,source,destination);return;}
 Rect src=*source,dest=*destination;dest.x+=detail_slide_offset;
 if(dest.x>=1212||dest.x+dest.w<=548)return;
 if(dest.x<548){int clipped=548-dest.x,pixels=divide(src.w*clipped,dest.w);src.x+=pixels;src.w-=pixels;dest.x=548;dest.w-=clipped;}
 if(dest.x+dest.w>1212){int visible=1212-dest.x;src.w=divide(src.w*visible,dest.w);dest.w=visible;}
 if(src.w>0&&dest.w>0)FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(renderer,texture,&src,&dest);
}
static void fitted_image(void *renderer,void *texture,int w,int h,int x,int y,int maxw,int maxh) {
 if(!texture||w<1||h<1||w>8192||h>8192)return;
 int width=maxw,height=divide(maxw*h,w);
 if(height>maxh){height=maxh;width=divide(maxh*w,h);}
 Rect dest={x+(maxw-width)/2,y+(maxh-height)/2,width,height};
 Rect src={0,0,w,h};
 detail_copy(renderer,texture,detail_drawing?&src:0,&dest);
}
/* Capture existing box art for reuse in the smaller detail layout. */
int menu_copy(void *renderer,void *texture,const Rect *src,const Rect *dest) {
 native_art=texture;native_width=dest->w;native_height=dest->h;
 return 0; /* Foreground is drawn by the cover/detail view, after its backdrop. */
}
static int measure(void *font,const char *s) {
 int w=0,h=0;if(FN(TTF_SizeUTF8,int (*)(void*,const char*,int*,int*))(font,s,&w,&h)<0)return 0;return w;
}
static int game_center_y(void *font,const char *value,int y) {
 int w=0,h=0;FN(TTF_SizeUTF8,int (*)(void*,const char*,int*,int*))(font,value,&w,&h);
 if(h<=0)return y;
 if(y<72)return (72-h)/2;
 if(y>=650){int top=650+(70-(h*2+1))/2-3;return top+(y<680?0:h+1);}
 if(y>=95&&y<=545)return 92+divide(y-95,45)*45+(42-h)/2;
 return y;
}
static void scroll_reset(const char *path) {
 if(!equal(scroll_path,path))return;
 copy(scroll_path,sizeof(scroll_path),path);scroll_start=FN(SDL_GetTicks,u32 (*)(void))();
 if(scroll_texture)FN(SDL_DestroyTexture,void (*)(void*))(scroll_texture);
 scroll_texture=0;scroll_width=0;
}
static void game_list_text(Entry *e,void *font,u32 color,int x,int y,int max,int selected) {
 const char *title=game_title(e);y=game_center_y(font,title,y);
 if(selected){
  scroll_reset(e->path);
  if(!game_settled()){text(font,title,color,x,y,max,0);return;}
  if(!scroll_texture&&measure(font,title)>max){
   Surface *s=FN(TTF_RenderUTF8_Blended,Surface* (*)(void*,const char*,u32))(font,title,color);
   if(s){scroll_start=FN(SDL_GetTicks,u32 (*)(void))();scroll_width=s->w;scroll_height=s->h;scroll_texture=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(GLOBAL(ren,void*),s);FN(SDL_FreeSurface,void (*)(void*))(s);}
  }
  if(scroll_texture){
   unsigned travel=scroll_width>max?scroll_width-max:0,duration=divide(travel*1000,30),cycle=duration+2400;
   unsigned elapsed=FN(SDL_GetTicks,u32 (*)(void))()-scroll_start;
   unsigned phase=elapsed-divide(elapsed,cycle)*cycle,offset=phase<=1200?0:divide((phase-1200)*30,1000);
   if(offset>travel)offset=travel;
   Rect src={offset,0,max,scroll_height},dest={x,y,max,scroll_height};
   FN(SDL_RenderCopy,int (*)(void*,void*,const Rect*,const Rect*))(GLOBAL(ren,void*),scroll_texture,&src,&dest);return;
  }
 }
 text(font,title,color,x,y,max,0);
}
/* A compact, neutral filename row uses an alpha-mask page icon. */
static void *game_filename_font(void) {
 if(!filename_font_checked){filename_font_checked=1;filename_font=FN(TTF_OpenFont,void* (*)(const char*,int))("/oem/vendor/bin/default.ttf",18);}
 return filename_font?filename_font:GLOBAL(fsm,void*);
}
static void *inline_icon_font;
static int inline_font_checked;
static unsigned char inline_alpha[INLINE_ICON_SIZE*INLINE_ICON_SIZE];
/* Decode once per cached tint. Large owned RGBA surfaces preserve smooth alpha
 * at the menu's small display size without adding SDL imports or drive assets. */
static void *game_mask_texture(void *renderer,void *font,int kind,u32 tint) {
 if(!inline_font_checked){inline_font_checked=1;inline_icon_font=FN(TTF_OpenFont,void* (*)(const char*,int))("/oem/vendor/bin/default.ttf",128);}
 const unsigned char *encoded=inline_icons[kind];unsigned filled=0;
 while(filled<sizeof(inline_alpha)){unsigned count=*encoded++,alpha=*encoded++;while(count--&&filled<sizeof(inline_alpha))inline_alpha[filled++]=alpha;}
 void *texture=0;Surface *s=FN(TTF_RenderUTF8_Blended,Surface* (*)(void*,const char*,u32))(inline_icon_font?inline_icon_font:font,"MM",WHITE);
 if(s){PixelFormat *f=s->format;
  if(f&&f->bytes==4&&f->amask&&s->pixels){
   int gy=0,ya=0;
   for(int y=0;y<s->h;y++){
    int gx=0,xa=0;
    for(int x=0;x<s->w;x++){
     unsigned alpha=inline_alpha[gy*INLINE_ICON_SIZE+gx];u32 color=tint;
     if(kind>=1&&kind<=3)color=kind==1||(kind==2&&gx<64)?SELECTED_COLOR:FILENAME_COLOR;
     u32 pixel=(((color&255)>>f->rloss)<<f->rshift)|((((color>>8)&255)>>f->gloss)<<f->gshift)|((((color>>16)&255)>>f->bloss)<<f->bshift)|((alpha>>f->aloss)<<f->ashift);
     unsigned char *out=s->pixels+y*s->pitch+x*4;for(int b=0;b<4;b++)out[b]=pixel>>(b*8);
     xa+=INLINE_ICON_SIZE;while(xa>=s->w){gx++;xa-=s->w;}
    }
    ya+=INLINE_ICON_SIZE;while(ya>=s->h){gy++;ya-=s->h;}
   }
   mask_width[kind]=s->w;mask_height[kind]=s->h;texture=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,s);
  }
  FN(SDL_FreeSurface,void (*)(void*))(s);
 }
 return texture;
}
static void game_filename(void *renderer,Entry *e) {
 void *font=game_filename_font();const char *name=base_name(e->path);
 if(!filename_texture)filename_texture=game_mask_texture(renderer,font,0,FILENAME_COLOR);
 int x=548,w=0,h=0;
 FN(TTF_SizeUTF8,int (*)(void*,const char*,int*,int*))(font,name,&w,&h);
 int center_y=618,y=center_y-h/2;
 if(filename_texture){Rect dest={x,center_y-10,18,20},src={0,0,mask_width[0],mask_height[0]};detail_copy(renderer,filename_texture,&src,&dest);}
 text(font,name,FILENAME_COLOR,x+28,y,636,0);
}
static int game_icon_variant(Entry *e) {
 Entry *entries=GLOBAL(ents,Entry*);int selected=GLOBAL(sel,int);
 if(selected>=0&&selected<GLOBAL(ne,int)&&e==entries+selected)return 2;
 return game_backdrop_active()?1:0;
}
static u32 game_icon_color(int variant) {return variant==2?SELECTED_COLOR:variant==1?WHITE:0xff9b8d8du;}
/* Classify semantics, not just the native MENU/DIR/SCORE label. */
static int game_row_kind(Entry *e) {
 if(!equal(e->path,"recent")||(recent_level&&!equal(e->path,"none")))return 14;
 if(e->kind==1)return 5;
 if(e->kind==4&&(!equal(e->path,"back")||!equal(e->path,"done")||!equal(e->path,"cancel")||!equal(e->name,"Back")))return 5;
 if(e->kind==3)return -1;
 if(e->kind==4&&!FN(strncmp,int (*)(const char*,const char*,unsigned))(e->path,"backup-",7))return 11;
 if(e->kind==4&&!equal(e->path,"2600"))return 6;
 if(e->kind==4&&!equal(e->path,"7800"))return 7;
 if((e->kind==2&&drive_index(e->path)>=0)||!FN(strncmp,int (*)(const char*,const char*,unsigned))(e->path,"drive:",6))return 13;
 if(e->kind==2||!equal(e->tag,"DIR"))return 8;
 if(!equal(e->tag,"SCORE")||!equal(e->tag,"SCORES")||!equal(e->path,"highscores")||!equal(e->path,"view")||!equal(e->path,"preview"))return 9;
 if((!equal(e->name,"Atari cartridge menu (original)")||!equal(e->name,"Play cartridge")))return 10;
 if(!equal(e->name,"Dump cartridge to USB")||!equal(e->name,"Backup cartridge to USB")||!equal(e->path,"backup"))return 11;
 if(!equal(e->path,"restore")||!equal(e->path,"confirm"))return 12;
 return !equal(e->tag,"MENU")?4:-1;
}
static void *game_menu_texture(Entry *e) {
 int kind=game_row_kind(e);if(kind<0)return 0;
 int variant=game_icon_variant(e);
 if(!row_textures[kind][variant])row_textures[kind][variant]=game_mask_texture(GLOBAL(ren,void*),GLOBAL(fsm,void*),kind,game_icon_color(variant));
 return row_textures[kind][variant];
}
/* Values are normalized to five stars; ties round up to a half-star. */
static int game_rating_halves(const char *s) {
 while(*s==' ')s++;if(*s<'0'||*s>'9')return -1;
 unsigned whole=0,fraction=0,place=100,scale=5;
 while(*s>='0'&&*s<='9'){if(whole>100)return -1;whole=whole*10+*s++-'0';}
 if(*s=='.'){s++;while(*s>='0'&&*s<='9'){if(place){fraction+=(*s-'0')*place;place=divide(place,10);}s++;}}
 while(*s==' ')s++;
 if(*s=='/'){s++;while(*s==' ')s++;scale=0;while(*s>='0'&&*s<='9'){if(scale>100)return -1;scale=scale*10+*s++-'0';}if(scale!=5&&scale!=10)return -1;}
 else if(*s=='%'){scale=100;s++;}
 while(*s==' ')s++;if(*s)return -1;
 unsigned denominator=scale*1000,halves=divide((whole*1000+fraction)*10+denominator/2,denominator);
 return halves>10?10:halves;
}
static int game_rating(void *renderer,int y) {
 int halves=game_rating_halves(game_info.rating);if(halves<0)return 0;
 for(int i=0;i<5;i++){
  int kind=halves>=i*2+2?1:halves==i*2+1?2:3,index=kind-1;
  if(!rating_textures[index])rating_textures[index]=game_mask_texture(renderer,GLOBAL(fsm,void*),kind,SELECTED_COLOR);
  if(rating_textures[index]){Rect dest={872+i*28,y-1,24,24},src={0,0,mask_width[kind],mask_height[kind]};detail_copy(renderer,rating_textures[index],&src,&dest);}
 }
 return 1;
}
/* Controller row masks are built in; folder/menu artwork remains unchanged. */
static void *game_console_texture(Entry *e) {
 int system=!equal(e->tag,"2600")?0:!equal(e->tag,"7800")?1:-1;
 if(system<0||e->kind!=3)return 0;
 int variant=game_icon_variant(e),slot=system*3+variant;
 if(!console_checked[slot]){
  console_checked[slot]=1;console_width[slot]=console_height[slot]=20;
  console_texture[slot]=game_mask_texture(GLOBAL(ren,void*),GLOBAL(fsm,void*),6+system,game_icon_color(variant));
 }
 return console_texture[slot];
}
/* Cache wrapped description lines once; redraw only visible, clipped slices. */
static void description_clear(void) {
 for(int i=0;i<description_count;i++)if(description_textures[i])FN(SDL_DestroyTexture,void (*)(void*))(description_textures[i]);
 description_count=0;description_ready=0;description_active=0;
}
static void description_draw(void *renderer) {
 const int x=548,y=416,width=664,height=168,step=28;
 if(!description_ready){
  const char *s=game_info.description;void *font=GLOBAL(fsm,void*);
  while(*s&&description_count<96){char line[320];int n=0,last=0,next;
   while(s[n]&&n<300){next=n+1;while(s[next]&&((unsigned char)s[next]&192)==128&&next<310)next++;
    for(int j=n;j<next;j++)line[j]=s[j];line[next]=0;
    if(measure(font,line)>width&&n)break;n=next;if(s[n-1]==' ')last=n;
   }
   if(s[n]&&last)n=last;if(!n)break;copy(line,n+1,s);s+=n;while(*s==' ')s++;
   int i=description_count++;Surface *surface=FN(TTF_RenderUTF8_Blended,Surface* (*)(void*,const char*,u32))(font,line,WHITE);
   description_textures[i]=0;description_widths[i]=0;description_heights[i]=0;
   if(surface){description_widths[i]=surface->w;description_heights[i]=surface->h;description_textures[i]=FN(SDL_CreateTextureFromSurface,void* (*)(void*,void*))(renderer,surface);FN(SDL_FreeSurface,void (*)(void*))(surface);}
  }
  description_ready=1;description_start=expansion_start+GAME_EXPAND_MS+GAME_CONTENT_MS;
 }
 int total=description_count?(description_count-1)*step+description_heights[description_count-1]:0;
 unsigned travel=total>height?total-height:0,offset=0;
 description_active=travel>0;
 if(travel){unsigned duration=divide(travel*1000,18),cycle=duration+3200;
  unsigned elapsed=FN(SDL_GetTicks,u32 (*)(void))()-description_start;if((int)elapsed<0)elapsed=0;unsigned phase=elapsed-divide(elapsed,cycle)*cycle;
  offset=phase<1600?0:divide((phase-1600)*18,1000);if(offset>travel)offset=travel;
 }
 for(int i=0;i<description_count;i++){
  int top=y+i*step-(int)offset,h=description_heights[i],skip=top<y?y-top:0;
  if(top+h<=y||top>=y+height||!description_textures[i])continue;
  Rect src={0,skip,description_widths[i]>width?width:description_widths[i],h-skip};
  Rect dest={x,top+skip,src.w,src.h};if(dest.y+dest.h>y+height)dest.h=src.h=y+height-dest.y;
  detail_copy(renderer,description_textures[i],&src,&dest);
 }
}
static void detail_label(const char *value,int x,int y,int width,u32 color) {
 text(GLOBAL(fsm,void*),value,color,x,y,width,0);
}
static void game_cover_view(void *renderer,Entry *e);
static void game_details(void *renderer,Entry *e) {
 game_load(renderer,e);detail_drawing=1;int incoming=game_content_offset();
 if(incoming){detail_slide_offset=incoming-664;game_cover_view(renderer,e);}
 detail_slide_offset=incoming;
 if(game_images[0])fitted_image(renderer,game_images[0],game_width[0],game_height[0],548,96,664,60);
 else text(GLOBAL(fmid,void*),game_info.title[0]?game_info.title:e->name,WHITE,548,108,664,0);
 if(game_images[1])fitted_image(renderer,game_images[1],game_width[1],game_height[1],548,176,300,216);
 else if(cover_texture&&!equal(cover_path,e->path))fitted_image(renderer,cover_texture,cover_w,cover_h,548,176,300,216);
 else if(native_art&&!equal(cover_path,e->path))fitted_image(renderer,native_art,native_width,native_height,548,176,300,216);
 else {void *image=folder_icon(renderer,(const char*)ADDR_cur);if(image)fitted_image(renderer,image,folder_w,folder_h,548,176,300,216);else text(GLOBAL(fsm,void*),"Artwork unavailable",game_muted(),698,274,300,1);}
 char line[240];int y=184;
 if(game_info.year[0]||game_info.players[0]){print(line,sizeof(line),"%s%s%s%s",game_info.year,game_info.year[0]&&game_info.players[0]?"  |  ":"",game_info.players,game_info.players[0]?" players":"");detail_label(line,872,y,340,WHITE);y+=32;}
 if(game_info.genre[0]){detail_label(game_info.genre,872,y,340,game_muted());y+=32;}
 if(game_info.rating[0]){if(!game_rating(renderer,y)){print(line,sizeof(line),"Rating: %s",game_info.rating);detail_label(line,872,y,340,game_muted());}y+=32;}
 if(game_info.developer[0]){print(line,sizeof(line),"Developer: %s",game_info.developer);detail_label(line,872,y,340,game_muted());y+=32;}
 if(game_info.publisher[0]){print(line,sizeof(line),"Publisher: %s",game_info.publisher);detail_label(line,872,y,340,game_muted());}
 description_draw(renderer);
 game_filename(renderer,e);detail_drawing=0;detail_slide_offset=0;
}

static void game_cover_view(void *renderer,Entry *e) {
 Rect panel=game_panel();int pad=20+divide((panel.w-360)*8,360),x=panel.x+pad,width=panel.w-pad*2,center=panel.x+panel.w/2;
 text(GLOBAL(fmid,void*),game_settled()?game_title(e):e->name,WHITE,center,108,width,1);
 if(cover_checked&&!equal(cover_path,e->path)){
  if(native_art)fitted_image(renderer,native_art,native_width,native_height,x,168,width,400);
  else if(cover_texture)fitted_image(renderer,cover_texture,cover_w,cover_h,x,168,width,400);
  else {void *image=folder_icon(renderer,(const char*)ADDR_cur);if(image)fitted_image(renderer,image,folder_w,folder_h,x,168,width,400);else text(GLOBAL(fsm,void*),"Artwork unavailable",MUTED,center,342,width,1);}
 }
}

static void game_back_view(void *renderer) {
 const char *path=(const char*)ADDR_cur;Rect panel=game_panel();int x=panel.x+20,center=panel.x+panel.w/2,width=panel.w-40;
 text(GLOBAL(fmid,void*),base_name(path),WHITE,center,108,width,1);
 void *image=folder_icon(renderer,path);
 if(image)fitted_image(renderer,image,folder_w,folder_h,x,168,width,320);
 text(GLOBAL(fsm,void*),"Back to parent folder",WHITE,center,518,width,1);
 text(GLOBAL(fsm,void*),"Press Fire to go back",MUTED,center,566,width,1);
}
