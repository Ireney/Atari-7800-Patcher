# Read-only score decoder. Input is decimal bytes from od, never executable data.
# Mapping rows: H game-id title codec; P console first-page last-page title.
# Optional layout rows: L console file offset count stride score-offset bytes multiplier codec title.
function hx(s, n,i,c) { n=0;s=toupper(s);for(i=1;i<=length(s);i++){c=index("0123456789ABCDEF",substr(s,i,1))-1;if(c<0)return -1;n=n*16+c}return n }
function num(s) { return s ~ /^[0-9]+$/ }
function char5(n) { return substr("ABCDEFGHIJKLMNOPQRSTUVWXYZ_.- '?",n+1,1) }
function initials(a,b) { return char5(a%32) char5(int(a/32)*4+int(b/64)) char5(b%32) }
function used(start,len, i) {for(i=start;i<start+len&&i<n;i++)if(data[i]!=255&&data[i]!=0)return 1;return 0}
function value(start,bytes,codec,scale, i,v,b,a,c) {
    if(start<0||start+bytes>n)return "?"
    v=0
    for(i=0;i<bytes;i++){
        b=data[start+(codec=="le"?bytes-i-1:i)]
        if(codec=="bcd"){a=int(b/16);c=b%16;if(a>9||c>9)return "?";v=v*100+a*10+c}
        else v=v*256+b
    }
    return sprintf("%.0f",v*scale)
}
function emit(key,title,detail, i) {
    gsub(/[\t\r\n]/," ",title);gsub(/[\t\r\n]/," ",detail)
    printf "V\t%s_%s\t%s\t%s",file_index,key,substr(title,1,90),substr(detail,1,50)
    for(i=0;i<5;i++){gsub(/[\t\r\n]/," ",rows[i]);printf "\t%s",substr(rows[i],1,50)}
    printf "\n"
}
function clear_rows(i){for(i=0;i<5;i++)rows[i]=""}
function packed(start,codec,scale, i,p,a,b,score,any,valid) {
    clear_rows();any=0;valid=1
    for(i=0;i<5;i++){
        p=start+i*5;a=data[p];b=data[p+1]
        if(p+5>n||int(b/32)%2!=0){valid=0;break}
        score=value(p+2,3,codec,scale);if(score=="?"){valid=0;break}
        if(score!="0"){rows[i]=sprintf("%d. %s  %s",i+1,initials(a,b),score);any=1}
    }
    if(!valid){clear_rows();rows[0]="Score format not recognized"}
    else if(!any)rows[0]="No high scores recorded"
    return valid
}
BEGIN {
    FS="\t";n=0
    while((getline line < mapping)>0){
        split(line,f,"\t")
        if(f[1]=="H"){id=hx(f[2]);games[id]=f[3];codecs[id]=f[4]}
        if(f[1]=="P"&&f[2]==console){for(p=hx(f[3]);p<=hx(f[4]);p++)pages[p]=f[5]}
    }
    close(mapping)
    if(layouts!="")while((getline line < layouts)>0){
        fields=split(line,f,"\t")
        if(fields==5&&f[1]=="G"&&f[2]==console&&length(f[3])==4){
            id=hx(f[3]);if(id>=0&&(f[5]=="le"||f[5]=="bcd")){games[id]=f[4];codecs[id]=f[5]}continue
        }
        if(fields!=11||f[1]!="L"||f[2]!=console||f[3]!=file)continue
        valid=1;for(i=4;i<=9;i++)if(!num(f[i]))valid=0
        if(!valid||f[4]>32767||f[5]<1||f[5]>5||f[6]<1||f[6]>128||f[7]>127||f[8]<1||f[8]>4||(f[9]<1||f[9]>1000))continue
        if(f[10]!="le"&&f[10]!="be"&&f[10]!="bcd")continue
        k=++nl;offsets[k]=f[4]+0;counts[k]=f[5]+0;strides[k]=f[6]+0;score_offsets[k]=f[7]+0;widths[k]=f[8]+0;multipliers[k]=f[9]+0;layout_codecs[k]=f[10];titles[k]=f[11]
        if(nl>=64)break
    }
    close(layouts)
    FS=" "
}
{for(i=1;i<=NF;i++){if(n>=32768)exit;data[n++]=$i+0}}
END {
    if(kind=="hsc"){
        if(n!=2048||data[2]!=104||data[3]!=131||data[4]!=170||data[5]!=85||data[6]!=156){
            clear_rows();rows[0]="Unrecognized HSC save file";emit("invalid",fallback,"Saved file retained unchanged");exit
        }
        for(slot=0;slot<69;slot++){
            if(data[179+slot]==127||data[248+slot]==127)continue
            id=data[41+slot]*256+data[110+slot];mode=int(data[179+slot]/4)
            title=(id in games)?games[id]:sprintf("Game ID %04X",id)
            detail=sprintf("High Score Cart - mode %02d",mode)
            codec=(id in codecs)?codecs[id]:""
            if(codec=="le")packed(317+slot*25,"le",data[41+slot]>=128?10:1)
            else if(codec=="bcd")packed(317+slot*25,"bcd",1)
            else {clear_rows();rows[0]="Score decoder unavailable";rows[1]="Game-specific format"}
            emit(slot,title " (mode " mode ")",detail)
        }
        exit
    }
    if(n!=32768){clear_rows();rows[0]="Unrecognized EEPROM size";emit("invalid",fallback,"Saved file retained unchanged");exit}
    # Explicit game layouts take precedence over generic page identification.
    for(k=1;k<=nl;k++){
        begin=offsets[k];span=(counts[k]-1)*strides[k]+score_offsets[k]+widths[k]
        if(begin+span>n||!used(begin,span))continue
        clear_rows();valid=1
        for(i=0;i<counts[k];i++){
            score=value(begin+i*strides[k]+score_offsets[k],widths[k],layout_codecs[k],multipliers[k])
            if(score=="?"){valid=0;break}rows[i]=sprintf("%d. %s",i+1,score)
        }
        if(!valid){clear_rows();rows[0]="Invalid score encoding"}
        emit("layout" k,titles[k],"Game-specific SaveKey layout")
        for(p=int(begin/64);p<=int((begin+span-1)/64);p++)covered[p]=1
    }
    if(console==7800){
        for(block=0;block<255;block++){
            begin=24576+block*32
            if(data[begin]==255)break
            if(!used(begin,32))continue
            if(covered[int(begin/64)])continue
            id=data[begin]*256+data[begin+1];mode=data[begin+2]
            title=(id in games)?games[id]:sprintf("Game ID %04X",id)
            if(mode>3){clear_rows();rows[0]="Non-score game data";rows[1]="Score decoder unavailable"}
            else packed(begin+3,"bcd",1)
            emit("e" block,title " (mode " mode ")","7800basic SaveKey / AtariVox")
        }
    }else{
        for(p=1;p<512;p++){
            if(covered[p]||!used(p*64,64))continue
            title=(p in pages)?pages[p]:sprintf("SaveKey page %03X",p)
            if(title in listed)continue
            listed[title]=1;clear_rows();rows[0]="Saved game data found";rows[1]="Score decoder unavailable";rows[2]="Needs a game-specific layout"
            emit("p" p,title,"SaveKey / AtariVox")
        }
    }
}
