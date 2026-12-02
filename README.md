# oracle-free-vm-retry

Oracle Cloud ka **Always Free** ARM server (`VM.Standard.A1.Flex`, 2 OCPU / 12 GB)
banane ki koshish — **GitHub ke apne server par, 24x7**. Laptop ya phone chalu
rakhne ki zaroorat nahi.

Oracle ka "free" ARM shape bahut bhari rehta hai — `Out of host capacity` aata
rehta hai. Yahi workflow har 5 minute ek koshish karta hai, aur **jitne din lage
utne din** karta rehta hai. Server ban gaya to apne-aap ek **Issue** khol deta
hai (uska mail aa jaata hai), jisme public IP hoti hai.

## Kya-kya chahiye (Secrets)

Repo > **Settings** > **Secrets and variables** > **Actions** > New repository secret

| Secret | Kahan se | Kaise |
|---|---|---|
| `OCI_USER_OCID` | Oracle Console > Profile > My profile | `ocid1.user...` |
| `OCI_TENANCY_OCID` | Oracle Console > Profile > Tenancy | `ocid1.tenancy...` |
| `OCI_FINGERPRINT` | Profile > API keys | key ka fingerprint |
| `OCI_KEY` | API key add karte waqt | **poora** `.pem` file ka text, `-----BEGIN PRIVATE KEY-----` se `-----END PRIVATE KEY-----` tak |
| `SSH_PUBLIC_KEY` | `ssh-key-....key.pub` | poora ek line ka content (`ssh-rsa AAAA... user@machine`) |
| `OCI_REGION` | optional | default `ap-hyderabad-1` |

## Chalane ka tareeqa

- Apne-aap: har 5 minute (GitHub ka sabse chhota antar)
- Haath se: **Actions** tab > `oracle-free-vm-retry` > **Run workflow**

## Kaise pata chalega ki ban gayi

Repo ke **Issues** me naya issue aayega — naam: `VPS ban gayi — ...`
Usme `public_ip` aur `ssh` ki line hogi.

## Kabhi paisa nahi lagega

Sirf `VM.Standard.A1.Flex` (2 OCPU / 12 GB) maangta hai — jo Always Free ke andar
hai. Koi paid shape, bada boot volume ya add-on nahi.

## Dhyan

- GitHub **60 din** tak is repo me koi halchal na ho to scheduled workflow apne-aap
  band kar deta hai. Tab repo me kuch bhi commit karke ya Actions se chala kar
  dobara chalu kar sakte ho.
- GitHub ka 5-minute timer kabhi 5-15 minute der kar sakta hai — capacity ke
  intezaar me isse koi fark nahi padta.

---

_02 Dec 2026 19:56 UTC: schedule resync ke liye chhota commit (GitHub ka scheduled-workflow bug)._ 
