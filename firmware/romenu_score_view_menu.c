/* The backend supplies bounded, read-only score rows; no save is edited here. */
static void hs_view_entries(void) {
 char *p=hs_catalog;int found=0;
 while(*p){char line[640],*parts[10];int j=0,n=0;
  while(*p&&*p!='\n'){if(j<639)line[j++]=*p;p++;}if(*p)p++;line[j]=0;
  parts[n++]=line;for(j=0;line[j]&&n<10;j++)if(line[j]=='\t'){line[j]=0;parts[n++]=line+j+1;}
  if(n>=4&&parts[0][0]=='V'&&!parts[0][1]){char action[64];print(action,64,"score:%s",parts[1]);hs_entry(parts[2],action);
   Entry *e=GLOBAL(ents,Entry*)+GLOBAL(ne,int)-1;copy(e->tag,16,"SCORE");found++;
  }
 }
 if(!found)hs_entry("No saved high scores found","none");
 if(hs_page>0)hs_entry("Previous games","newer");
 if(hs_more)hs_entry("More games","older");
 if(found)GLOBAL(sel,int)=1;
}
static void hs_view_details(Entry *e) {
 char *p=hs_catalog;
 if(FN(strncmp,int (*)(const char*,const char*,unsigned))(e->path,"score:",6)){
  caption(e->name,342,WHITE);caption("Select a game to view scores",392,MUTED);return;
 }
 while(*p){char line[640],*parts[10];int j=0,n=0;
  while(*p&&*p!='\n'){if(j<639)line[j++]=*p;p++;}if(*p)p++;line[j]=0;
  parts[n++]=line;for(j=0;line[j]&&n<10;j++)if(line[j]=='\t'){line[j]=0;parts[n++]=line+j+1;}
  if(n>=4&&parts[0][0]=='V'&&!parts[0][1]&&!equal(parts[1],e->path+6)){
   caption(parts[2],342,WHITE);caption(parts[3],376,MUTED);
   for(j=4;j<n&&j<9;j++)if(*parts[j])caption(parts[j],414+(j-4)*32,WHITE);
   return;
  }
 }
}
