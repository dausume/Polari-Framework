"""
@module appstore.custom.agent_hosting

Open-weight AGENTS by category, and the external hosts that can run or train them (Dustin 2026-12-23: "in the Open
Weight section ... make different categories of agents like our existing open weight model for mapping objects and
3d scanning from normal pictures"; "add Hetzner and Featherless as additional external agent host options while
accounting for different types and giving instructions on how to set up agents with them on the page").

Data, not rows: no row class changes (adding fields to an existing row class does not migrate its table). Every
price and licence carries its as-of date and its source, as ai-7 and ai-9 do.

- AGENT_CATEGORIES: what an agent is for. The fork pins (ai-9) are grouped by them through ROLE_CATEGORY; robot
  agents (mfc-agent) are categories of their own.
- ROBOT_OPEN_WEIGHT_MODELS: base models for the robot categories, with code AND weights licences (usable needs both
  open and open bases underneath).
- AGENT_HOSTS: external hosts by TYPE (what they bill, what work they take), with the budget rule (Dustin
  2026-12-23: fixed monthly, or prepaid credit of an amount we set; never usage that can fluctuate) and setup steps.

@consumers
  - appstore.objects.appstore_hosting._shared.hosting_options_payload (billing per option, agent_hosts)
  - appstore.objects.appstore_forks._shared.fork_pins_payload (categories)
  - shelving.custom.agent_curriculum (BASE_MODELS)
  - polari-platform-angular /ai-hosting
"""

AS_OF = '2026-12-23'

#: what an agent is for -> title, what it does, where it runs. 'runs' is the honest placement of the WORKING agent.
AGENT_CATEGORIES = (
    dict(key='reasoning-chat', title='Chat and reasoning', what='assistant chat, tool-calling proposals',
         runs='local LocalAI, a rented box, or an intermediary endpoint'),
    dict(key='speech', title='Speech in and out', what='transcription, meeting audio, text-to-speech',
         runs='local LocalAI or a rented box'),
    dict(key='vision', title='Vision', what='image understanding, detection',
         runs='local LocalAI or a rented box'),
    dict(key='3d-reconstruction', title='3D scanning and object mapping from ordinary photos',
         what='depth and meshes from normal pictures (depth-anything.cpp, free-splatter.cpp, trellis2cpp)',
         runs='local LocalAI sibling ports, or a rented GPU box (the scanning arc is shelved on dev-scan-1)'),
    dict(key='robot-arm', title='Robot arm agents (tool level)',
         what='reach, grasp, lift, transport, place, insert, release, dock (mfc-agent)',
         runs='TRAINED on a GPU host or on local CPUs (small state-based policies); RUN locally beside the machine'),
    dict(key='robot-tool', title='Gantry, hoist, jig-lift and vice agents (tool level)',
         what='traverse / lock / index the plate; attach / haul / hold; raise / lower; seat / clamp / feed',
         runs='classical controllers first, run locally; small learned policies only where control falls short'),
    dict(key='robot-orchestration', title='Tool orchestration agents',
         what='sequence a step, hand off between tools, share a load, change a tool head, clear a path',
         runs='locally, symbolic first'),
    dict(key='serving', title='Serving runtimes', what='the servers that host the agents above (LocalAI)',
         runs='wherever the agents run'),
)
CATEGORY_KEYS = tuple(c['key'] for c in AGENT_CATEGORIES)
#: ai-9 fork role -> agent category
ROLE_CATEGORY = {'server': 'serving', 'text': 'reasoning-chat', 'speech-in': 'speech', 'speech-out': 'speech',
                 'meeting-audio': 'speech', 'vision': 'vision', '3d': '3d-reconstruction',
                 'mesh': '3d-reconstruction', 'other': 'serving'}

#: Robot base models (read 2026-12-23: GitHub license API, Hugging Face model API and cards).
ROBOT_OPEN_WEIGHT_MODELS = (
    dict(name='SmolVLA (lerobot/smolvla_base)', category='robot-arm', framework='pytorch (LeRobot)',
         params=450046176, code='Apache-2.0', weights='apache-2.0',
         base='HuggingFaceTB/SmolVLM2-500M-Video-Instruct (apache-2.0)', verdict='usable',
         src='https://huggingface.co/lerobot/smolvla_base ; https://github.com/huggingface/lerobot'),
    dict(name='RDT (rdt-170m, rdt-1b)', category='robot-arm', framework='pytorch', params=None, code='MIT',
         weights='mit', base='not checked', verdict='usable (base encoders not yet checked)',
         src='https://huggingface.co/robotics-diffusion-transformer/rdt-170m ; '
             'https://github.com/thu-ml/RoboticsDiffusionTransformer'),
    dict(name='HPT (small 3.1M .. xlarge 226.8M)', category='robot-tool', framework='pytorch', params=3100000,
         code='MIT', weights='none stated', base='',
         verdict='unclear: the model cards declare no licence (code MIT); its stem/trunk/head layout fits per-tool '
                 'agents', src='https://github.com/liruiw/HPT ; https://huggingface.co/liruiw/hpt-base'),
    dict(name='ACT / Diffusion Policy (LeRobot checkpoints)', category='robot-arm', framework='pytorch (LeRobot)',
         params=None, code='MIT (originals), Apache-2.0 (LeRobot)', weights='apache-2.0', base='',
         verdict='usable as ARCHITECTURES; their checkpoints are for other robots and sim tasks',
         src='https://huggingface.co/lerobot/act_aloha_sim_transfer_cube_human ; https://github.com/tonyzhaozh/act ; '
             'https://github.com/real-stanford/diffusion_policy'),
    dict(name='Octo (small, base 1.5)', category='robot-arm', framework='jax/flax + tensorflow (not pytorch)',
         params=None, code='MIT', weights='mit', base='', verdict='open, but not pytorch: a port would be needed',
         src='https://github.com/octo-models/octo ; https://huggingface.co/rail-berkeley/octo-base-1.5'),
    dict(name='CrossFormer', category='robot-arm', framework='jax/flax + tensorflow (not pytorch)', params=None,
         code='MIT', weights='mit', base='', verdict='open and cross-embodiment, but not pytorch',
         src='https://github.com/rail-berkeley/crossformer ; https://huggingface.co/rail-berkeley/crossformer'),
    dict(name='OpenVLA 7B', category='robot-arm', framework='pytorch', params=7541237184, code='MIT',
         weights='mit (card)', base='Llama-2 language model (Llama 2 Community License)',
         verdict='unclear: MIT card on a Llama-2 base', src='https://huggingface.co/openvla/openvla-7b'),
    dict(name='pi0 / pi0.5 (openpi)', category='robot-arm', framework='jax first, pytorch path', params=3501372176,
         code='Apache-2.0', weights='gemma', base='google/paligemma-3b-pt-224',
         verdict='excluded: Gemma terms on the weights',
         src='https://huggingface.co/lerobot/pi0_base ; https://github.com/Physical-Intelligence/openpi'),
    dict(name='GR00T N1.5 3B', category='robot-arm', framework='pytorch', params=2724163520, code='Apache-2.0',
         weights='NVIDIA OneWay Noncommercial License', base='', verdict='excluded: non-commercial weights',
         src='https://huggingface.co/nvidia/GR00T-N1.5-3B ; https://github.com/NVIDIA/Isaac-GR00T'),
)

#: host billing types. fixed_cost: True fits the budget rule as stated; None = fits only with a condition met.
BILLING_TYPES = {
    'flat-monthly': dict(title='Flat monthly price', fixed_cost=True,
                         rule='fits: the same amount each month'),
    'prepaid-credit': dict(title='Prepaid credit of an amount we set', fixed_cost=None,
                           rule='fits when WE set the amount and auto top-up stays off; Featherless GPU '
                                'Cloud volumes still bill below zero, so delete them when done'),
    'subscription': dict(title='Monthly subscription', fixed_cost=True, rule='fits: the same amount each month'),
    'usage-hourly': dict(title='Usage billed by the hour or second', fixed_cost=False,
                         rule='excluded: the bill moves with usage'),
    'not-checked': dict(title='Billing terms not checked', fixed_cost=None, rule='check before choosing'),
}
WORKLOADS = ('inference', 'training')
BUDGET_RULE = ('Dustin 2026-12-23: only fixed, budgetable cost - a monthly subscription or flat monthly price, or '
               'prepaid credit of an amount we set (no automatic top-up, no overdraft); never usage that can '
               'fluctuate')

#: external agent hosts by type. option: the RemoteHostingOption row it prices (ai-7).
AGENT_HOSTS = (
    dict(name='hetzner-gex45', option='hetzner-gex45', provider='Hetzner', host_type='dedicated GPU server',
         billing='flat-monthly', workloads=['inference', 'training'],
         categories=['reasoning-chat', 'speech', 'vision', '3d-reconstruction', 'robot-arm', 'robot-tool'],
         sovereignty='your-cloud', energy='renewable: Hetzner states its Finnish park has run on renewable '
                                        'electricity since its 2018 build (hydropower guarantee of origin 2025-2026)',
         caveats=['order the MONTHLY price; the page also lists an hourly rate',
                  'the optional 10G uplink is the only usage charge (EUR 1.00 per TB over 20 TB): leave it off',
                  'prices are excl. VAT; one-time setup fee EUR 209.00'],
         setup={'inference': [
             'Order the GEX45 at its monthly price in Hetzner\'s console, without the 10G uplink add-on.',
             'Install a Linux image on it, then the NVIDIA driver and the NVIDIA container toolkit.',
             'Run the same pinned LocalAI container (its GPU image) as on a local host: see the pinned forks.',
             'Firewall it to your isle only (its address, or a WireGuard tunnel).',
             'Connect it in the store: openai_compatible, base_url = the server\'s https endpoint '
             '(a key is optional when it is firewalled to you).'],
             'training': [
             'Order and prepare the server as above (driver and container toolkit).',
             'Run PyTorch (CUDA) and mujoco-core in a container on it.',
             'Copy the task environments, demonstrations and curriculum from Polari (mfc-agent). The data leaves '
             'the isle, onto a machine you rent and control.',
             'Train with checkpoints on the server\'s disk, so a stopped run resumes.',
             'Copy the trained policies back and record each as a policy artifact (file, licence, version).',
             'Cancel the server when the month\'s work is done: cancellation is immediate, so the cost stays the '
             'one month.']},
         src='https://www.hetzner.com/dedicated-rootserver/gex44 ; '
             'https://www.hetzner.com/unternehmen/nachhaltigkeit/', as_of=AS_OF),
    dict(name='hetzner-gex131', option='hetzner-gex131', provider='Hetzner', host_type='dedicated GPU server',
         billing='flat-monthly', workloads=['inference', 'training'],
         categories=['reasoning-chat', 'vision', '3d-reconstruction', 'robot-arm'],
         sovereignty='your-cloud', energy='as hetzner-gex45 (Hetzner\'s statement covers its parks)',
         caveats=['EUR 1,499.00 per month plus EUR 1,499.00 setup, excl. VAT: beyond current needs',
                  'order the MONTHLY price; leave the 10G uplink off'],
         setup={'inference': ['As hetzner-gex45.'], 'training': ['As hetzner-gex45.']},
         src='https://www.hetzner.com/dedicated-rootserver/gex131', as_of=AS_OF),
    dict(name='featherless-gpu-cloud', option='featherless-gpu-cloud-mi325x', provider='Featherless AI',
         host_type='GPU jobs on prepaid credit (AMD MI325X, PyTorch on ROCm)', billing='prepaid-credit',
         workloads=['training', 'inference'], categories=['robot-arm', 'robot-tool', '3d-reconstruction'],
         sovereignty='your-cloud', energy='not stated by Featherless',
         caveats=['a SEPARATE console (console.cloud.featherless.ai, same login) with its OWN credit ($10 to '
                  '$10,000, whole dollars) and its OWN scoped API keys: the serverless $5 credit does not train',
                  'auto top-up is off until an owner switches it on; at zero, running instances stop (container '
                  'disks erased) and Run Jobs fail, but network volumes keep billing and the balance CAN go below '
                  'zero: delete volumes when done',
                  'ROCm: code that depends on CUDA-only parts does not run; smoke-test first',
                  'an instance starts only when credit covers one hour of its rate; a Run Job sets aside credit for '
                  'its time limit'],
         setup={'training': [
             'Sign in at console.cloud.featherless.ai (same Featherless login) and add credit of the exact amount '
             'you choose; leave auto top-up off.',
             'Create a GPU Cloud API key on the Credentials page with the narrowest scopes (Instances: write) and '
             'an expiry. It is a different key from the serverless one; store it the same way (never in chat).',
             'Install the featherless-cloud CLI on the machine that submits jobs (a human step: it is an install).',
             'Create a network volume (e.g. featherless-cloud volume create training --gb 20) and copy the code, '
             'task environments and demonstrations onto it (volume cp).',
             'Submit a Run Job: featherless-cloud exec --template featherless/rocm-pytorch --gpu-count 1 '
             '--volume training:/workspace --env HF_HOME=/workspace/hf --timeout <seconds, max 24 h> -- <command>. '
             'The base model is named INSIDE the script (a Hugging Face id, e.g. lerobot/smolvla_base), and '
             'HF_HOME on the volume keeps the download for the next run.',
             'Write checkpoints to the volume, so the next Run Job resumes from them.',
             'Copy the trained policies back (volume cp -r), record each as a policy artifact, then DELETE the '
             'volume: it bills until deleted, even below zero.'],
             'inference': ['Possible on an instance, but robot agents run locally beside the machine; use this for '
                           'batch evaluation only.']},
         src='https://featherless.ai/platform/gpucloud/ondemand ; https://docs.cloud.featherless.ai/account/billing ; '
             'https://docs.cloud.featherless.ai/get-started/credentials ; '
             'https://docs.cloud.featherless.ai/examples/fine-tune-run-job', as_of=AS_OF),
    dict(name='featherless-gpu-cloud-instance', option='featherless-gpu-cloud-instance-mi325x',
         provider='Featherless AI', host_type='GPU instance on prepaid credit (AMD MI325X, PyTorch on ROCm)',
         billing='prepaid-credit', workloads=['training', 'inference'],
         categories=['robot-arm', 'robot-tool', '3d-reconstruction'], sovereignty='your-cloud',
         energy='not stated by Featherless',
         caveats=['bills until you STOP it: a forgotten instance spends the credit down (it then stops and its '
                  'container disk is erased); keep work on a network volume',
                  'same console, credit and keys as Run Jobs; volumes bill below zero'],
         setup={'training': [
             'Add GPU Cloud credit of the amount you choose (auto top-up left off).',
             'Create a network volume, then launch an instance from the PyTorch (ROCm) template with 1 GPU and '
             'the volume mounted; connect by SSH or JupyterLab.',
             'Develop and smoke-test the training script interactively; keep code, data and checkpoints on the '
             'volume.',
             'STOP the instance whenever you step away (a stopped instance pays no compute).',
             'Long or repeatable runs: submit them as Run Jobs instead, which stop billing when the command '
             'exits.'],
             'inference': ['Serve a model on the instance\'s HTTPS port (vLLM template) for batch evaluation; '
                           'stop it afterwards.']},
         src='https://featherless.ai/platform/gpucloud/ondemand ; https://docs.cloud.featherless.ai/instances/manage',
         as_of=AS_OF),
    dict(name='featherless-serverless', option='featherless-serverless-payg', provider='Featherless AI',
         host_type='serverless inference endpoint (intermediary)', billing='prepaid-credit',
         workloads=['inference'], categories=['reasoning-chat', 'speech', 'vision'],
         sovereignty='intermediary', energy='not stated by Featherless',
         caveats=['inference only: it cannot train, and it serves no robot policies',
                  'the $25/month Chat plan excludes app/API traffic and background automation: agents need '
                  'Pay-As-You-Go credit (from $5, never expires, billed per token)',
                  'another party processes the data (the privacy-filter recommendation applies)',
                  'auto top-up is an opt-in checkbox, OFF by default; the dashboard says it exists "so requests '
                  'don\'t fail", i.e. at zero requests fail rather than overdraw; alerts below $5 and at empty '
                  '(account dashboard, 2026-12-23). Dustin is testing that no top-up happens: until then, '
                  'observed, not proven'],
         setup={'inference': [
             'Buy Pay-As-You-Go credit of the amount you choose.',
             'Leave "Enable auto top-up" UNCHECKED (the default) and keep both balance alerts on, so the spend '
             'stops at the credit bought.',
             'Create an API key on the Featherless dashboard (step 2, Create key). Copy it straight into Polari: '
             'never into a chat or a file.',
             'In the store, open Featherless, click Load the model catalogue and choose a model by its Hugging '
             'Face id. Nothing is loaded in advance: each request names its model, and any public model with '
             '100+ downloads of a supported architecture is available.',
             'Paste the key into the password field and click Select, save key & validate. The key is stored '
             'chmod 600 on the backend and never shown again; the validate step makes one small paid request.',
             'Your own fine-tuned model: connect your Hugging Face account on Featherless (Pay-As-You-Go, up to 10 '
             'private slots, compatible classes up to 72B, full safetensors weights at fp16, not LoRA or GGUF).']},
         src='https://featherless.ai/pricing ; https://featherless.ai/docs/model-compatibility ; '
             'https://featherless.ai/docs/getting-started ; https://featherless.ai/llms.txt', as_of=AS_OF),
)
#: billing of hosting options checked on their own pages (others stay 'not-checked')
OPTION_BILLING = {h['option']: h['billing'] for h in AGENT_HOSTS}


def billing_of(option_name):
    """-> (billing type, its BILLING_TYPES entry) for a RemoteHostingOption name."""
    b = OPTION_BILLING.get(option_name, 'not-checked')
    return b, BILLING_TYPES[b]


def agent_hosts_payload():
    """The /ai-hosting agent-hosts section: hosts with their type, billing and budget verdict, and setup steps."""
    out = []
    for h in AGENT_HOSTS:
        bt = BILLING_TYPES[h['billing']]
        out.append(dict(h, billing_title=bt['title'], fixed_cost=bt['fixed_cost'], budget_rule=bt['rule']))
    return dict(hosts=out, categories=list(AGENT_CATEGORIES), budget_rule=BUDGET_RULE,
                robot_models=list(ROBOT_OPEN_WEIGHT_MODELS),
                note='robot agents are TRAINED remotely or on local CPUs, and RUN locally beside the machines')


def categorise_pins(pins):
    """ai-9 pins -> {category: [pin names]} through ROLE_CATEGORY (an unknown role falls under 'serving')."""
    out = {k: [] for k in CATEGORY_KEYS}
    for p in pins:
        out[ROLE_CATEGORY.get(p.get('role', 'other'), 'serving')].append(p.get('name', ''))
    return out
