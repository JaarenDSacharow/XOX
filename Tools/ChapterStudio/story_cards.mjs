// Original fallback plates for the reader. Run in Tools/ChapterStudio.
import {chromium} from 'playwright-core';
import {mkdirSync} from 'node:fs';
mkdirSync('../ue/out',{recursive:true});
const browser=await chromium.launch({channel:'chrome'});
try{
  for(const [name,width,height] of [['City',1920,1080],['Portrait',800,800]]){
    const p=await browser.newPage({viewport:{width,height}});
    await p.evaluate(name=>{
      const canvas=document.createElement('canvas');
      document.body.style.margin='0';
      document.body.append(canvas);
      const w=canvas.width=innerWidth,h=canvas.height=innerHeight;
      const c=canvas.getContext('2d');
      const rect=(color,...args)=>{c.fillStyle=color;c.fillRect(...args);};
      const path=(color,d)=>{c.fillStyle=color;c.fill(new Path2D(d));};
      const disc=(color,x,y,r)=>{c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();};
      let seed=37;
      const rand=()=>((seed=seed*16807%2147483647)/2147483647);
      if(name==='City'){
        const grad=c.createLinearGradient(0,0,0,670);
        ['#201831','#733048','#ed5947','#ffa363'].forEach((v,i)=>grad.addColorStop(i/3,v));
        rect(grad,0,0,w,h);
        disc('#ffce8a',1285,345,240);
        for(let i=0;i<15;i++)rect('#e64a42',1035,365+i*16,500,1+i*.68);
        for(let i=0;i<58;i++)rect('#ffb27344',rand()*w,rand()*455,rand()*320,rand()*4);
        for(let j=0;j<3;j++){
          const ink=['#713046','#381e39','#16152a'][j];
          for(let x=-5;x<w;){
            const y=Math.round(155+j*105+rand()*220+175*Math.exp(-(((x-1285)/320)**2)));
            const wide=45+Math.floor(rand()*108);
            rect(ink,x,y,wide,h-y);
            rect(ink,x+10,y-18,wide/2,19);
            rect(ink,x+20,y-rand()*95,3,100);
            rect('#fd835264',x,y,3,290);
            for(let xx=x+8;xx<x+wide-8;xx+=13)for(let yy=y+10;yy<795;yy+=17)
              if(rand()<.36)rect(rand()>.86?'#ffb16b':'#ff795843',xx,yy,7,8);
            x+=wide+Math.floor(rand()*10);
          }
        }
        for(let x=0;x<w;x+=6)for(let y=x%12/2;y<770;y+=6)disc('#13132648',x,y,1.1);
        for(let i=0;i<4;i++){
          c.beginPath();c.moveTo(0,15+i*40);c.quadraticCurveTo(540,315+i*42,1920,12+i*9);
          c.lineWidth=3+i;c.strokeStyle='#171321';c.stroke();
        }
        path('#101123','M0 620L1920 567V580L0 643ZM0 723L1920 665V1080H0Z');
        for(let x=56;x<w;x+=176)rect('#101123',x,573+(w-x)*.025,11,180);
      }else{
        // angular, anonymous fighter with tied hair and a raised taped fist
        path('#ffad69','M92 800L148 538 304 444 337 353 299 278 181 478 76 509 126 409 49 454 171 212 273 156 306 85 411 36 562 66 620 119 637 206 612 218 603 298 627 338 602 349 570 420 493 414 485 470 542 505 589 428 652 366 730 376 764 446 710 555 683 800Z');
        path('#101021','M101 800L154 545 316 450 345 356 302 253 285 283 221 413 102 493 150 384 70 435 184 219 286 160 315 91 419 45 551 72 615 131 633 202 603 209 597 304 619 334 594 344 565 415 482 406 474 473 543 516 595 437 660 375 723 382 756 450 702 558 677 800Z');
        path('#34223b','M316 160L357 99 412 66 532 84 462 99 514 114 409 113ZM364 335L412 260 449 316 584 229 578 306 606 330 578 333 555 391 479 381 395 453 426 387ZM188 556L314 478 380 515 288 538 244 654 219 607 154 700ZM395 568L488 498 515 535 437 661Z');
        path('#121123','M486 285L595 271 544 302 573 316 525 310ZM332 207L442 148 404 225 533 146 468 244 374 279Z');
        path('#9c4345','M584 471L628 420 673 442 729 417 745 451 696 535 646 508ZM515 631L584 500 690 552 658 717 601 678 654 638Z');
        path('#ff8859','M573 529L674 573 581 545ZM564 559L668 606 581 578ZM548 594L648 632 539 613ZM599 455L658 389 705 392 651 399Z');
      }
    },name);
    await p.screenshot({path:'../ue/out/T_Story'+name+'.png',omitBackground:true});
    await p.close();
  }
}finally{await browser.close();}
