/* Included by romenu_panel.c: use the existing renderer and controller actions. */
static int hs_page,hs_more;
static u32 menu_last_activation;
static int menu_activation_seen;
static void hs_request(const char *action);
static void hs_preview(int page);
static int hs_level,hs_system,hs_drive,hs_count[2],hs_result;
static char hs_backup[32],hs_title[128],hs_hint[128];
static char hs_catalog[12288],hs_message[128];
static void hs_entry(const char *name,const char *action) {
 Entry *entries=GLOBAL(ents,Entry*);int n=GLOBAL(ne,int);
 if(n>=240)return;
 Entry *e=entries+n;FN(memset,void* (*)(void*,int,unsigned))(e,0,sizeof(*e));
 e->kind=4;e->count=-1;copy(e->name,300,name);copy(e->tag,16,"MENU");copy(e->path,600,action);GLOBAL(ne,int)=n+1;
}
static void hs_load(void) {
 char raw[128],*p,*line;int system,count;
 read_file("/tmp/romenu-highscores.tsv",hs_catalog,sizeof(hs_catalog));
 p=hs_catalog;
 while(*p){line=p;while(*p&&*p!='\n')p++;if(*p)p++;
  if(line[0]=='S'&&line[1]=='\t'){
   system=FN(atoi,int (*)(const char*))(line+2);
   const char *q=line+2;while(*q&&*q!='\t')q++;
   count=*q?FN(atoi,int (*)(const char*))(q+1):0;
   if(system==2600||system==7800)hs_count[system==7800]=count;
  }
 }
 {char *q=hs_catalog;hs_page=0;hs_more=0;
  while(*q){if(q[0]=='P'&&q[1]=='\t'){hs_page=FN(atoi,int (*)(const char*))(q+2);while(*q&&*q!='\t')q++;q++;while(*q&&*q!='\t')q++;if(*q)hs_more=FN(atoi,int (*)(const char*))(q+1);break;}while(*q&&*q!='\n')q++;if(*q)q++;}
 }
 read_file("/tmp/romenu-highscores-result",raw,sizeof(raw));
 copy(hs_message,sizeof(hs_message),raw);for(p=hs_message;*p;p++)if(*p=='\n'||*p=='\r')*p=' ';
}
#include "romenu_score_view_menu.c"
static void hs_show(int level) {
 int i;char title[128];hs_level=level;GLOBAL(ne,int)=0;GLOBAL(sel,int)=0;GLOBAL(top,int)=0;
 copy((char*)ADDR_cur,512,"High scores");hs_title[0]=0;hs_hint[0]=0;
 if(level==1){
  copy(hs_title,128,"High scores");hs_entry("Back","back");hs_entry("Atari 2600","2600");hs_entry("Atari 7800","7800");
 }else if(level==2){
  print(hs_title,128,"Atari %d high scores",hs_system);hs_entry("Back","back");
  hs_entry("View current high scores","view");hs_entry("Back up high scores","backup");hs_entry("Restore high scores","restore");
 }else if(level==3||level==4){
  print(hs_title,128,"Atari %d: %s drive",hs_system,level==3?"backup":"restore");hs_entry("Back","back");
  for(i=0;i<ndrives;i++){char action[16];print(action,16,"drive:%d",i);hs_entry(drives[i].label,action);}
  if(!ndrives)hs_entry("No USB drives available","none");
 }else if(level==5){
  char *p=hs_catalog;int found=0;print(hs_title,128,"Atari %d backups",hs_system);hs_entry("Back","back");
  while(*p){char line[180],*parts[6];int n=0,j=0;
   while(*p&&*p!='\n'){if(j<179)line[j++]=*p;p++;}if(*p)p++;line[j]=0;
   parts[n++]=line;for(j=0;line[j]&&n<6;j++)if(line[j]=='\t'){line[j]=0;parts[n++]=line+j+1;}
   if(n>=5&&parts[0][0]=='B'&&FN(atoi,int (*)(const char*))(parts[1])==hs_system&&FN(atoi,int (*)(const char*))(parts[2])==hs_drive){
    print(title,128,"%s (%s %s)",parts[3],parts[4],!equal(parts[4],"1")?"file":"files");hs_entry(title,parts[3]);found++;
   }
  }
  if(!found)hs_entry("No backups found","none");
  if(hs_page>0)hs_entry("Newer backups","newer");
  if(hs_more)hs_entry("Older backups","older");
 }else if(level==6){
  print(hs_title,128,"Restore Atari %d scores?",hs_system);hs_entry("Cancel","cancel");hs_entry("Restore selected backup","confirm");hs_entry("View backup high scores","preview");
 }else if(level==8||level==9){
  if(level==9)print(hs_title,128,"Atari %d: %s scores",hs_system,hs_backup);else print(hs_title,128,"Atari %d current high scores",hs_system);hs_entry("Back","back");hs_view_entries();
 }else if(level==7){
  copy(hs_title,128,"High-score result");hs_entry("Back to high scores","done");
 }
 GLOBAL(art_due,int)=-1;GLOBAL(art_show,int)=-1;
}
static void hs_request(const char *action) {
 char request[128];print(request,sizeof(request),"%s\t%d\t%d\t%s\n",action,hs_system,hs_drive,hs_backup);
 FN(write_file,void (*)(const char*,const char*))("/tmp/romenu-highscores-request",request);
 FN(finish,void (*)(int))(20);
}
static void hs_preview(int page) {
 char request[128];print(request,sizeof(request),"preview\t%d\t%d\t%s:%d\n",hs_system,hs_drive,hs_backup,page);
 FN(write_file,void (*)(const char*,const char*))("/tmp/romenu-highscores-request",request);FN(finish,void (*)(int))(20);
}
/* Stable ordering keeps connected drives in their native order. */
static int menu_root_rank(const Entry *e) {
 if(!equal(e->path,"recent"))return 0;
 if(e->kind==2)return 1;
 if(e->kind==0)return 2;
 if(!equal(e->path,"highscores"))return 3;
 return 4;
}
static void menu_group_actions(void) {
 Entry *entries=GLOBAL(ents,Entry*),temporary;int n=GLOBAL(ne,int),i,j,selected=GLOBAL(sel,int);
 for(i=0;i<n;i++){
  if(!equal(entries[i].name,"Atari cartridge menu (original)"))copy(entries[i].name,sizeof(entries[i].name),"Play cartridge");
  if(entries[i].kind==0||entries[i].kind==4)copy(entries[i].tag,sizeof(entries[i].tag),"MENU");
  FN(memcpy,void* (*)(void*,const void*,unsigned))(&temporary,entries+i,sizeof(Entry));
  for(j=i;j>0&&menu_root_rank(entries+j-1)>menu_root_rank(&temporary);j--)
   FN(memcpy,void* (*)(void*,const void*,unsigned))(entries+j,entries+j-1,sizeof(Entry));
  FN(memcpy,void* (*)(void*,const void*,unsigned))(entries+j,&temporary,sizeof(Entry));
  if(selected==i)selected=j;else if(selected>=j&&selected<i)selected++;
 }
 GLOBAL(sel,int)=selected;
}
static void recent_show(void) {
 char raw[10000],*p,*line,*name,*path;int count=0,index;
 recent_level=1;GLOBAL(ne,int)=0;GLOBAL(sel,int)=0;GLOBAL(top,int)=0;
 copy((char*)ADDR_cur,512,"Recently played");
 hs_entry("Back","back");GLOBAL(ents,Entry*)[0].kind=1;
 read_file("/tmp/romenu-recent.tsv",raw,sizeof(raw));p=raw;
 while(*p&&count<10){
  line=p;while(*p&&*p!='\n')p++;if(!*p)break;*p++=0;
  name=line;while(*name&&*name!='\t')name++;if(!*name)continue;*name++=0;
  path=name;while(*path&&*path!='\t')path++;if(!*path)continue;*path++=0;
  if(path[0]!='/'||length(path)>=600||length(name)>=300||(equal(line,"2600")&&equal(line,"7800")))continue;
  /* Native covers use the catalog index stored in Entry.count. */
  const char **games=GLOBAL(games,const char**);int total=GLOBAL(ng,int);
  for(index=0;index<total;index++)if(games[index*4+2]&&!equal(games[index*4+2],path))break;
  if(index==total)continue;
  hs_entry(name,path);Entry *e=GLOBAL(ents,Entry*)+GLOBAL(ne,int)-1;e->kind=3;e->count=index;copy(e->tag,16,line);count++;
 }
 if(!count)hs_entry("No recently played games","none");
 game_checked=0;detail_valid=0;scroll_reset("");for(int i=0;i<12;i++)title_valid[i]=0;
 GLOBAL(art_due,int)=-1;GLOBAL(art_show,int)=-1;
}
void menu_enter(const char *path,const char *highlight) {
 recent_level=0;
 for(int i=0;i<12;i++)title_valid[i]=0;
 game_checked=0;detail_valid=0;scroll_reset("");
 FN(enter,void (*)(const char*,const char*))(path,highlight);
 if(!equal((const char*)ADDR_cur,(const char*)ADDR_root)){
  /* enter() allocates a capacity of at least 256 entries. */
  if(GLOBAL(ne,int)<GLOBAL(cape,int))hs_entry("High scores","highscores");
  if(GLOBAL(ne,int)<GLOBAL(cape,int))hs_entry("Recently played","recent");
  menu_group_actions();
 }
 if(!hs_result){char raw[128];read_file("/tmp/romenu-highscores-resume",raw,sizeof(raw));hs_result=1;
  if(raw[0]=='1'){menu_last_activation=FN(SDL_GetTicks,u32 (*)(void))();menu_activation_seen=1;hs_load();hs_show(7);}
  else if(raw[0]=='2'||raw[0]=='3'||raw[0]=='4'){menu_last_activation=FN(SDL_GetTicks,u32 (*)(void))();menu_activation_seen=1;char *q=raw+2;hs_system=FN(atoi,int (*)(const char*))(q);while(*q&&*q!='\t')q++;if(*q)hs_drive=FN(atoi,int (*)(const char*))(q+1);if(raw[0]=='4'){q++;while(*q&&*q!='\t')q++;if(*q){copy(hs_backup,sizeof(hs_backup),q+1);for(char *r=hs_backup;*r;r++)if(*r=='\n'||*r=='\r')*r=0;}}hs_load();hs_show(raw[0]=='4'?9:raw[0]=='3'?8:5);}

 }
}
void menu_up(void) {
 if(recent_level){recent_level=0;menu_enter((const char*)ADDR_root,"");return;}
 if(!hs_level){FN(go_up,void (*)(void))();return;}
 if(hs_level==1){hs_level=0;menu_enter((const char*)ADDR_root,"");}
 else if(hs_level==2||hs_level==7)hs_show(1);
 else if(hs_level==3||hs_level==4||hs_level==8)hs_show(2);
 else if(hs_level==9)hs_show(6);
 else if(hs_level==6){copy(hs_backup,sizeof(hs_backup),"0");hs_request("list");}
 else if(hs_level==5)hs_show(4);
 else hs_show(5);
}
void menu_act(int action) {
 if(action>=1&&action<=4)game_navigation();
 int selected=GLOBAL(sel,int),n=GLOBAL(ne,int);Entry *entries=GLOBAL(ents,Entry*);char choice[600];
 if(action==5||action==6){u32 now=FN(SDL_GetTicks,u32 (*)(void))();
  int repeated=menu_activation_seen&&(u32)(now-menu_last_activation)<300;
  menu_last_activation=now;menu_activation_seen=1;if(repeated)return;
 }
 if(action==6){if(hs_level||recent_level)menu_up();else FN(act,void (*)(int))(action);return;}
 if(action!=5){FN(act,void (*)(int))(action);return;}
 if(selected<0||selected>=n)return;copy(choice,600,entries[selected].path);
 if(recent_level){
  if(entries[selected].kind==1){menu_up();return;}
  if(entries[selected].kind==3)FN(act,void (*)(int))(action);
  return;
 }
 if(!hs_level){
  if(!equal(choice,"recent")){recent_show();return;}
  if(equal(choice,"highscores")){FN(act,void (*)(int))(action);return;}
  init();hs_load();hs_show(1);return;
 }
 if(!equal(choice,"back")||!equal(choice,"done")){menu_up();return;}
 if(!equal(choice,"none"))return;
 if(hs_level==1){hs_system=!equal(choice,"7800")?7800:2600;hs_show(2);}
 else if(hs_level==2){
  if(!equal(choice,"view")){copy(hs_backup,sizeof(hs_backup),"0");hs_request("view");}
  else hs_show(!equal(choice,"backup")?3:4);
 }
 else if(hs_level==3||hs_level==4){hs_drive=FN(atoi,int (*)(const char*))(choice+6);
  if(hs_drive<0||hs_drive>=ndrives)return;
  if(hs_level==3){hs_backup[0]=0;hs_request("backup");}else {copy(hs_backup,sizeof(hs_backup),"0");hs_request("list");}
 }else if(hs_level==5||hs_level==8||hs_level==9){
  if(!equal(choice,"older")||!equal(choice,"newer")){
   int page=hs_page+(!equal(choice,"older")?1:-1);if(page<0)page=0;
   if(hs_level==9)hs_preview(page);else {print(hs_backup,sizeof(hs_backup),"%d",page);hs_request(hs_level==8?"view":"list");}
  }else if(hs_level==5){copy(hs_backup,sizeof(hs_backup),choice);hs_show(6);}
 }
 else if(hs_level==6){if(!equal(choice,"confirm"))hs_request("restore");else if(!equal(choice,"preview"))hs_preview(0);else menu_up();}
}
static int hs_slot(Entry *e) {
 if(!hs_level)return !equal(e->path,"highscores")?3:-1;
 if(hs_level==1){if(!equal(e->path,"2600"))return 6;if(!equal(e->path,"7800"))return 7;return 3;}
 if(hs_level==8||hs_level==9)return hs_system==2600?6:7;
 if(hs_level==2)return !equal(e->path,"view")?8:!equal(e->path,"restore")?5:!equal(e->path,"backup")?4:(hs_system==2600?6:7);
 if(hs_level==3)return 4;
 if(hs_level==4||hs_level==5||hs_level==6)return 5;
 return 3;
}
static void hs_details(Entry *e) {
 char detail[128];
 if(!hs_level){caption("High scores",342,WHITE);caption("Manage USB score backups",392,MUTED);caption("Press Fire to open",436,WHITE);}
 else if(hs_level==1){caption(e->name,342,WHITE);
  if(!equal(e->path,"2600")||!equal(e->path,"7800")){
   int system=!equal(e->path,"7800");print(detail,128,"%d saved-score %s",hs_count[system],hs_count[system]==1?"file":"files");caption(detail,392,MUTED);
  }else caption("Return to the game menu",392,MUTED);
  caption("Press Fire to open",436,WHITE);
 }else if(hs_level==8||hs_level==9){hs_view_details(e);}
 else if(hs_level==2){caption(e->name,342,WHITE);caption(!equal(e->path,"view")?"Read currently saved scores":!equal(e->path,"restore")?"Replace saved-score files":"Keep a copy on your USB drive",392,MUTED);caption(!equal(e->path,"view")?"Press Fire to view":"Press Fire to choose a drive",436,WHITE);}
 else if(hs_level==6){caption(hs_backup,342,WHITE);caption("Replaces current score files",384,MUTED);caption("Recovery copy saved first",422,MUTED);caption(!equal(e->path,"preview")?"Press Fire to browse scores":"Cancel is selected by default",466,WHITE);}
 else if(hs_level==7){
  int start=0,row=0,len=length(hs_message);caption("High-score result",342,WHITE);
  while(start<len&&row<4){char line[40];int end=start+28,j;if(end>len)end=len;
   if(end<len){int space=end;while(space>start&&hs_message[space]!=' ')space--;if(space>start)end=space;}
   for(j=start;j<end;j++)line[j-start]=hs_message[j];line[end-start]=0;
   caption(line,382+row*30,MUTED);start=end;while(hs_message[start]==' ')start++;row++;
  }
  caption("Press Fire to continue",532,WHITE);
 }
 else {caption(e->name,342,WHITE);caption(!equal(e->path,"none")?"Choose Back to return":(!equal(e->path,"older")||!equal(e->path,"newer"))?"Press Fire to change page":hs_level==5?"Press Fire to review restore":"Press Fire to select",410,MUTED);}
}
