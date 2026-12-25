import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { Profile } from "./account/profile";
import { ExerciseLibrary } from "./training/exercise-library";
import { TrainingPeriods, type PeriodView } from "./training/training-periods";
import { ManualWorkout } from "./records/manual-workout";
import { BodyEntry, bodyKinds, type BodyKind } from "./records/body-entry";
import { SourceBrowser, sourceFromHash, sourceHref, type SourceLink } from "./records/source-editor";
import { ModelChangeNotice, ModelStatus, type ModelNotice } from "./account/model-status";
import { ImportPreview } from "./imports/preview";
import { Trends, type Reference } from "./trends/trends";

const kinds = {
  workouts: "Workouts", nutrition: "Nutrition", bodyweight: "Bodyweight",
  measurements: "Limb Measurements",
};
type Kind = keyof typeof kinds;
const types = Object.keys(kinds) as Kind[];
type Page = "Upload" | "Trends" | "Profile" | "Exercise library" | "Training periods";
const destinations = ["Upload", "Trends", "Chat"] as const;
export type Account = { username: string; setupComplete: boolean; recordTypes: Kind[]; modelNotices?: ModelNotice[] };

export function isAccount(value: Partial<Account> | null): value is Account {
  return typeof value?.username === "string" && value.username.length > 0 &&
    typeof value.setupComplete === "boolean" && Array.isArray(value.recordTypes) &&
    value.recordTypes.every(kind => types.includes(kind));
}

function Upload({ username, refresh, kind, select, openLibrary, manageBlocks, startWorkout, workoutOpen, manual, body }: {
  username: string; refresh: () => void;
  kind: Kind; select: (kind: Kind) => void; openLibrary: () => void; manageBlocks: () => void;
  startWorkout: () => void; workoutOpen: boolean; manual: (visible: boolean) => ReactNode;
  body: (visible: boolean) => ReactNode;
}) {
  const [method, setMethod] = useState("Enter manually");
  return <>
    <div className="choices" role="group" aria-label="Record type">
      {types.map(key => <button key={key} aria-pressed={kind === key}
        onClick={() => select(key)}>{kinds[key]}</button>)}
    </div>
    <section className="surface">
      <h2>{kinds[kind]}</h2>
      <div className="choices" role="group" aria-label="Entry method">
        {["Enter manually", "Import text file"].map(item =>
          <button key={item} aria-pressed={item === method} onClick={() => setMethod(item)}>{item}</button>)}
      </div>
      {method === "Enter manually" &&
        kind === "workouts" && !workoutOpen && <div className="choices"><button onClick={startWorkout}>New workout</button>
          <button onClick={openLibrary}>Exercise library</button>
          <button onClick={manageBlocks}>Manage blocks</button></div>}
      {body(method === "Enter manually")}
      <ImportPreview refresh={refresh} username={username} kind={kind} kindLabel={kinds[kind]} active={method === "Import text file"} />
    </section>
    {manual(kind === "workouts" && method === "Enter manually")}
  </>;
}

type Draft = { text: string; reference?: Reference };
const written = (draft: Draft) => Boolean(draft.text || draft.reference);

function Chat({ full, toggleFull, close, drafts, setDrafts, active, setActive, openSource }: {
  full: boolean; toggleFull: () => void; close: () => void; active: number; setActive: (active: number) => void;
  drafts: Draft[]; setDrafts: (drafts: Draft[]) => void; openSource: (link: SourceLink) => void;
}) {
  const dirty = drafts.some(written);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const { text, reference } = drafts[active];
  const question = useRef<HTMLTextAreaElement>(null);
  const change = (next: Partial<Draft>) => setDrafts(drafts.map((draft, index) => index === active ? { ...draft, ...next } : draft));

  return <>
    <div className="chat-actions">
      <button onClick={toggleFull}>{full ? "Return to panel" : "Expand to full screen"}</button>
      {!full && <button onClick={close}>Close panel</button>}
    </div>
    <label>Conversation
      <select value={active} onChange={e => setActive(Number(e.target.value))}>
        {drafts.map((_, i) => <option key={i} value={i}>Conversation {i + 1}</option>)}
      </select>
    </label>
    <button onClick={() => { setActive(drafts.length); setDrafts([...drafts, { text: "" }]); }}>
      New conversation
    </button>
    {reference && <section className="profile-group" aria-label="Attached reference">
      <strong>Asking about · {reference.label}</strong>
      {reference.details.length > 0 && <ul>{reference.details.map((item, index) => <li key={index}>{item}</li>)}</ul>}
      <div className="choices">
        {reference.source && <button type="button" onClick={() => openSource(reference.source!)}>Open source</button>}
        <button type="button" onClick={() => { change({ reference: undefined }); question.current?.focus(); }}>Remove reference</button>
      </div>
    </section>}
    <label>Draft question
      <textarea ref={question} rows={6} value={text} aria-describedby="draft-info" onChange={e => change({ text: e.target.value })} />
    </label>
    <p id="draft-info">Drafts stay in this tab until you reload or sign out. Sending questions is not available yet.</p>
  </>;
}

export function Shell({ account, signOut, refresh }: {
  account: Account; refresh: () => void; signOut: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const [showModels, setShowModels] = useState(false);
  const modelPanels = <>
    {account.modelNotices?.map(notice => <ModelChangeNotice key={notice.id} notice={notice}
      username={account.username} refresh={refresh} openStatus={() => setShowModels(true)} />)}
    {showModels && <ModelStatus username={account.username} close={() => setShowModels(false)} />}
  </>;
  // Capture the entry route once. Finishing setup in this session stays on Upload,
  // even when the first weigh-in arrives in the same response.
  const [page, setPage] = useState<Page>(() =>
    account.setupComplete && account.recordTypes.length ? "Trends" : "Upload");
  const [visitedProfile, setVisitedProfile] = useState(false);
  const [visitedLibrary, setVisitedLibrary] = useState(false);
  const [visitedPeriods, setVisitedPeriods] = useState(false);
  const [periodView, setPeriodView] = useState<PeriodView>("blocks");
  const [workoutToEdit, setWorkoutToEdit] = useState<string>();
  const [workoutOpen, setWorkoutOpen] = useState(false);
  const [returnToWorkout, setReturnToWorkout] = useState(false);
  const workoutDirty = useRef(false);
  const bodyDirty = useRef<Partial<Record<BodyKind, boolean>>>({});
  const [weightVersion, setWeightVersion] = useState(0);
  const [sourceTarget, setSourceTarget] = useState(sourceFromHash);
  const [returnToSource, setReturnToSource] = useState(false);
  function setSourceLink(target?: SourceLink) {
    const hash = target ? sourceHref(target) : "";
    window.history.replaceState(null, "", window.location.pathname + window.location.search + hash);
    setSourceTarget(target);
  }
  const sourceDirty = useRef(false);
  const periodDirty = useRef(false);
  const openPeriods = (view: PeriodView) => {
    if (!periodDirty.current) setPeriodView(view);
    go("Training periods");
  };
  const [libraryVersion, setLibraryVersion] = useState(0);
  const libraryDirty = useRef(false);
  const openLibrary = () => go("Exercise library");
  const profileDirty = useRef(false);
  const markProfileDirty = (value: boolean) => { profileDirty.current = value; };
  const addWeight = () => { setUpload("bodyweight"); go("Upload"); };
  function leave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if ((profileDirty.current || libraryDirty.current || periodDirty.current || workoutDirty.current || sourceDirty.current ||
         Object.values(bodyDirty.current).some(Boolean) || drafts.some(written)) &&
        !window.confirm("Discard your unsaved changes and sign out?")) return;
    if (sourceTarget) setSourceLink(undefined);
    signOut(event);
  }
  const [upload, setUpload] = useState<Kind>("workouts");
  const [chat, setChat] = useState<"closed" | "panel" | "full">("closed");
  const [drafts, setDrafts] = useState<Draft[]>([{ text: "" }]);
  const [conversation, setConversation] = useState(0);
  const [menu, setMenu] = useState(false);
  const avatar = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const chatHeading = useRef<HTMLHeadingElement>(null);
  const full = chat === "full";
  const current = full ? "Chat" : page;

  useEffect(() => {
    function warn(event: BeforeUnloadEvent) {
      if (!profileDirty.current && !libraryDirty.current && !periodDirty.current && !workoutDirty.current && !sourceDirty.current &&
          !Object.values(bodyDirty.current).some(Boolean)) return;
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  useEffect(() => {
    if (!menu) return;
    function dismiss(event: Event) {
      if (!avatar.current?.parentElement?.contains(event.target as Node)) setMenu(false);
    }
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
    };
  }, [menu]);

  const focusAfterNavigation = useRef<typeof heading | typeof opener | null>(null);
  useLayoutEffect(() => {
    focusAfterNavigation.current?.current?.focus();
    focusAfterNavigation.current = null;
  });

  function go(next: Page | "Chat") {
    setMenu(false);
    const cover = chat === "panel" && window.matchMedia?.("(max-width: 48rem)").matches;
    if (next === "Chat") setChat("full");
    else {
      if (next === "Profile") setVisitedProfile(true);
      if (next === "Exercise library") setVisitedLibrary(true);
      if (next === "Training periods") setVisitedPeriods(true);
      setPage(next);
      if (full || cover) setChat("closed");
    }
    const target = next === "Chat" ? chatHeading : heading;
    if (current === next && !menu && !cover) target.current?.focus();
    else focusAfterNavigation.current = target;
  }

  function panel(open: boolean) {
    setChat(open ? "panel" : "closed");
    focusAfterNavigation.current = open ? chatHeading : opener;
  }

  function ask(reference: Reference) {
    setDrafts(drafts.map((draft, index) => index === conversation ? { ...draft, reference } : draft));
    panel(true);
  }

  function openSource(link: SourceLink) {
    if (sourceDirty.current && !window.confirm("Discard your source edit?")) return;
    sourceDirty.current = false;
    setSourceLink(link);
    go("Trends");
  }

  useEffect(() => {
    function showSourceLink() {
      const link = sourceFromHash();
      if (link) {
        if (sourceDirty.current && !window.confirm("Discard your source edit?")) {
          setSourceLink(sourceTarget);
          return;
        }
        sourceDirty.current = false;
        setSourceTarget(link);
        setPage("Trends");
        setChat("closed");
      }
    }
    if (sourceTarget) setPage("Trends");
    window.addEventListener("hashchange", showSourceLink);
    return () => window.removeEventListener("hashchange", showSourceLink);
  }, [sourceTarget?.kind, sourceTarget?.id]);

  const completing = useRef(!account.setupComplete);
  useLayoutEffect(() => {
    if (account.setupComplete && completing.current) {
      completing.current = false;
      profileDirty.current = false;
      heading.current?.focus();
    }
  }, [account.setupComplete]);

  if (!account.setupComplete) return <main className="setup-page">
    <header>PowerAgent</header>
    <small>Signed in as {account.username}</small>
    <button type="button" onClick={() => setShowModels(!showModels)}>Model status</button>
    {modelPanels}
    <h1>Profile setup</h1>
    <Profile setup username={account.username} refresh={refresh} dirty={markProfileDirty} addWeight={addWeight} />
    <form onSubmit={leave}><button>Sign out</button></form>
  </main>;

  return <div className="shell" onKeyDown={event => {
    if (event.key !== "Escape") return;
    if (menu) { setMenu(false); avatar.current?.focus(); }
    else if (chat === "panel") panel(false);
    else if (full) panel(true);
  }}>
    <header className="bar">
      <strong><span aria-hidden="true">❚┃━┃❚</span>PowerAgent</strong>
      <nav aria-label="Main">
        {destinations.map(item => <button key={item} onClick={() => go(item)}
          aria-current={current === item ? "page" : undefined}>{item}</button>)}
      </nav>
      <div className="account">
        <button className="avatar" ref={avatar} aria-label="Profile" aria-expanded={menu}
          aria-controls="account-options" aria-current={current === "Profile" ? "page" : undefined}
          onClick={() => setMenu(!menu)}>{account.username[0].toUpperCase()}</button>
        <div id="account-options" hidden={!menu}>
          <small>Signed in as {account.username}</small>
          <button onClick={() => go("Profile")}>View profile</button>
          <button onClick={openLibrary}>Exercise library</button>
          <button onClick={() => openPeriods(periodView)}>Training periods</button>
          <button onClick={() => { setMenu(false); setShowModels(true); }}>Model status</button>
          <form id="sign-out" onSubmit={leave}><button>Sign out</button></form>
        </div>
      </div>
    </header>
    {modelPanels}
    <div className={'workspace ' + chat}>
      <main hidden={full} className="page">
        <div className="page-title">
          <h1 tabIndex={-1} ref={heading}>{page}</h1>
          <button ref={opener} aria-expanded={chat === "panel"} aria-controls="chat"
            onClick={() => panel(chat !== "panel")}>{chat === "panel" ? "Hide chat panel" : "Open chat panel"}</button>
          {returnToSource && (page === "Training periods" || page === "Exercise library") &&
            <button onClick={() => { setReturnToSource(false); go("Trends"); }}>Return to source editor</button>}
          {returnToWorkout && (page === "Training periods" || page === "Exercise library") &&
            <button onClick={() => { setUpload("workouts"); setReturnToWorkout(false); go("Upload"); }}>Return to workout</button>}
        </div>
        <div hidden={page !== "Upload"}><Upload refresh={refresh} username={account.username} kind={upload} select={setUpload} openLibrary={openLibrary}
          manageBlocks={() => openPeriods("blocks")} workoutOpen={workoutOpen} startWorkout={() => setWorkoutOpen(true)}
          body={visible => bodyKinds.map(kind => <BodyEntry key={kind} kind={kind} username={account.username}
            active={visible && kind === upload && page === "Upload" && !full}
            dirty={value => { bodyDirty.current[kind] = value; }} refresh={refresh}
            saved={() => { if (kind === "bodyweight") setWeightVersion(previous => previous + 1); }} />)}
          manual={visible => workoutOpen && <div hidden={!visible}><ManualWorkout username={account.username}
            active={visible && page === "Upload" && !full} refresh={refresh} dirty={value => { workoutDirty.current = value; }}
            openLibrary={() => { setReturnToWorkout(true); openLibrary(); }}
            manageBlocks={() => { setReturnToWorkout(true); openPeriods("blocks"); }}
            editSaved={id => { setWorkoutToEdit(id); setReturnToWorkout(true); openPeriods("workouts"); }}
            cancel={() => {
              if (workoutDirty.current && !window.confirm("Discard your unsaved workout?")) return;
              workoutDirty.current = false;
              setWorkoutOpen(false);
              setReturnToWorkout(false);
            }} /></div>} /></div>
        <div hidden={page !== "Trends"}><Trends records={account.recordTypes} openPeriods={openPeriods}
          username={account.username} active={page === "Trends" && !full} refresh={refresh} ask={ask}
          setTarget={setSourceLink}
          openUpload={kind => { setUpload(kind); go("Upload"); }}
          target={sourceTarget}
          sourceBrowser={browser => <SourceBrowser {...browser} target={sourceTarget} setTarget={setSourceLink} ask={ask}
              active={page === "Trends" && !full} username={account.username}
              dirty={value => { sourceDirty.current = value; }}
              refresh={refresh}
              changed={changed => {
                browser.changed(changed);
                if (changed.kind === "bodyweight") setWeightVersion(previous => previous + 1);
              }}
              openLibrary={() => { setReturnToSource(true); openLibrary(); }}
              manageBlocks={() => { setReturnToSource(true); openPeriods("blocks"); }}
              editWorkoutDate={id => { setReturnToSource(true); setWorkoutToEdit(id); openPeriods("workouts"); }} />} /></div>
        <div className="profile-page" hidden={page !== "Profile"}>
          {visitedProfile && <Profile setup={false} username={account.username} refresh={refresh}
            dirty={markProfileDirty} addWeight={addWeight} openLibrary={openLibrary} libraryVersion={libraryVersion} weightVersion={weightVersion}
            openWeight={id => openSource({ kind: "bodyweight", id })} />}
        </div>
        <div hidden={page !== "Exercise library"}>
          {visitedLibrary && <ExerciseLibrary username={account.username} refresh={refresh} active={page === "Exercise library"}
            dirty={value => { libraryDirty.current = value; }}
            changed={() => setLibraryVersion(previous => previous + 1)} />}
        </div>
        <div hidden={page !== "Training periods"}>
          {visitedPeriods && <TrainingPeriods username={account.username} active={page === "Training periods"}
            view={periodView} setView={setPeriodView} refresh={refresh} dirty={value => { periodDirty.current = value; }}
            workoutToEdit={workoutToEdit} openedWorkout={() => setWorkoutToEdit(undefined)} />}
        </div>
      </main>
      <section role={full ? "main" : "complementary"} id="chat" aria-label="Chat"
        hidden={chat === "closed"} className="surface">
        <h1 ref={chatHeading} tabIndex={-1}>Chat</h1>
        <Chat drafts={drafts} setDrafts={setDrafts} active={conversation} setActive={setConversation} openSource={openSource} full={full} toggleFull={() => full ? panel(true) : go("Chat")} close={() => panel(false)} />
      </section>
    </div>
  </div>;
}
