#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Prepare a fresh copy of estkme-group/lpac v2.3.0 for a private stdin installer."""
from pathlib import Path
import subprocess
import sys

PIN='c2fcf5e4b21c712d54e35a11da2ad9ad134fb821'


def change(path, old, new):
    text=path.read_text()
    if text.count(old)!=1:
        raise ValueError('unexpected source layout')
    path.write_text(text.replace(old,new))


def prepare(repo, dest):
    dest.mkdir()
    # No local changes or build products from the checkout.
    archive=subprocess.check_output(['git','-C',repo,'archive','--format=tar',PIN])
    subprocess.run(['tar','-xf','-','-C',dest],input=archive,check=True)
    change(dest/'src/main.c','int main(int argc, char **argv) {',r'''int main(int argc, char **argv) {
    /* Never pass the matching ID, PIN or ICCID through execve. */
    char code[600], pin[64];
    char *download[] = {argv[0],"profile","download","-a",code,"-c",pin,NULL};
    if (argc == 2 && !strcmp(argv[1], "install-stdin")) {
        if (!fgets(code,sizeof code,stdin) || !strchr(code,'\n') ||
            !fgets(pin,sizeof pin,stdin) || !strchr(pin,'\n')) return 2;
        code[strcspn(code,"\n")] = 0;
        pin[strcspn(pin,"\n")] = 0;
        if (strncmp(code,"LPA:1$",6) || !getenv("COSMO_HOST")) return 2;
        argc = pin[0] ? 7 : 5;
        download[argc] = NULL;
        argv = download;
    } else if (argc == 3 && !strcmp(argv[1],"profile") && !strcmp(argv[2],"list")) {
        /* Read-only probe of this build with the real transport. */
    } else if (!(argc == 4 && !strcmp(argv[1],"notification") && !strcmp(argv[2],"process")
                 && getenv("COSMO_HOST") && strspn(argv[3],"0123456789")==strlen(argv[3]))) {
        return 2;
    }''')
    curl=dest/'driver/http/curl.c'
    change(curl,'    long response_code;', '    long response_code;\n    struct curl_slist *resolved = NULL;')
    change(curl,'    libcurl._curl_easy_setopt(curl, CURLOPT_SSL_VERIFYPEER, 0L);\n    libcurl._curl_easy_setopt(curl, CURLOPT_SSL_VERIFYHOST, 0L);',r'''    /* Only the reviewed SM-DP+ and the public IP chosen at preflight. */
    const char *host = getenv("COSMO_HOST"), *ip = getenv("COSMO_IP");
    char prefix[300], mapping[320];
    if (!host || !ip || strlen(host)>253 || strlen(ip)>45) goto err;
    snprintf(prefix,sizeof prefix,"https://%s/gsma/rsp2/es9plus/",host);
    if (strncmp(url,prefix,strlen(prefix))) goto err;
    snprintf(mapping,sizeof mapping,"%s:443:%s",host,ip);
    resolved = curl_slist_append(NULL,mapping);
    if (!resolved ||
        curl_easy_setopt(curl,CURLOPT_RESOLVE,resolved) ||
        curl_easy_setopt(curl,CURLOPT_PROXY,"") ||
        curl_easy_setopt(curl,CURLOPT_FOLLOWLOCATION,0L) ||
        curl_easy_setopt(curl,CURLOPT_SSL_VERIFYPEER,1L) ||
        curl_easy_setopt(curl,CURLOPT_SSL_VERIFYHOST,2L) ||
        curl_easy_setopt(curl,CURLOPT_CONNECTTIMEOUT,12L) ||
        curl_easy_setopt(curl,CURLOPT_TIMEOUT,45L)) goto err;''')
    change(curl,'    libcurl._curl_slist_free_all(headers);',
           '    libcurl._curl_slist_free_all(headers);\n    curl_slist_free_all(resolved);')
    change(curl,'    mem->data = realloc', '''    if (realsize > 8388608 - mem->size) return 0;
    mem->data = realloc''')
    change(dest/'cmake/git-version.cmake','set(LPAC_VERSION v0.0.0-unknown)','set(LPAC_VERSION v2.3.0-cosmarchy)')


if __name__=='__main__':
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
