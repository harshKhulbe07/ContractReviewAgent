import { useEffect, useRef, useMemo, useState } from "react";
import { Badge } from "../ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../ui/tabs";
import EventRowCompact from "./EventRowCompact";
import AgentFlowPanel from "./AgentFlowPanel";

const MAX_EVENTS = 150;

function EventsList({ events, running, endRef }) {
  const display = useMemo(() => {
    return events.length > MAX_EVENTS ? events.slice(-MAX_EVENTS) : events;
  }, [events]);

  return (
    <div className="flex-1 min-h-0 overflow-y-auto scroll-thin overscroll-contain bg-background/20">
      <div className="p-2 space-y-1">
        {display.length === 0 && (
          <p className="text-[11px] text-muted-foreground text-center py-8">Waiting for events…</p>
        )}
        {display.map((e, i) => (
          <EventRowCompact key={`${e.seq ?? i}-${e.ts}`} event={e} />
        ))}
        <div ref={endRef} />
      </div>
    </div>
  );
}

export default function LiveEventsPanel({ events, running, stopped, contractId }) {
  const endRef = useRef(null);
  const [tab, setTab] = useState("flow");

  const displayLen = events.length > MAX_EVENTS ? MAX_EVENTS : events.length;

  useEffect(() => {
    if (tab !== "events") return;
    endRef.current?.scrollIntoView({ behavior: running ? "smooth" : "auto", block: "end" });
  }, [displayLen, events.length, running, tab]);

  return (
    <aside className="flex flex-col flex-1 min-h-0 h-full w-full">
      <Tabs value={tab} onValueChange={setTab} className="flex flex-col flex-1 min-h-0 h-full">
        <div className="workspace-panel-header flex flex-col gap-2 pb-2 shrink-0">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              <span>Live activity</span>
              <Badge variant="secondary" className="text-[9px] h-4 px-1.5 tabular-nums font-normal normal-case">
                {events.length}
              </Badge>
            </div>
            {stopped ? (
              <span className="text-[9px] text-destructive font-medium normal-case">Stopped</span>
            ) : running ? (
              <span className="text-[9px] text-primary flex items-center gap-1 font-medium normal-case">
                <span className="w-1.5 h-1.5 rounded-full bg-primary thinking-dot" />
                Live
              </span>
            ) : null}
          </div>
          <TabsList className="h-7 w-full grid grid-cols-2 p-0.5 bg-muted/60">
            <TabsTrigger value="flow" className="text-[10px] h-6 px-2 data-[state=active]:bg-background">
              Agent flow
            </TabsTrigger>
            <TabsTrigger value="events" className="text-[10px] h-6 px-2 data-[state=active]:bg-background">
              Events
            </TabsTrigger>
          </TabsList>
        </div>

        {!contractId ? (
          <div className="flex-1 min-h-0 flex items-center justify-center p-4 bg-background/30">
            <p className="text-[11px] text-muted-foreground text-center leading-relaxed">
              Agent activity will stream here once you upload a contract.
            </p>
          </div>
        ) : (
          <>
            <TabsContent
              value="flow"
              className="flex-1 min-h-0 h-0 mt-0 overflow-hidden flex flex-col data-[state=inactive]:hidden"
            >
              <AgentFlowPanel events={events} stopped={stopped} />
            </TabsContent>
            <TabsContent
              value="events"
              className="flex-1 min-h-0 h-0 mt-0 overflow-hidden flex flex-col data-[state=inactive]:hidden"
            >
              <EventsList events={events} running={running} endRef={endRef} />
            </TabsContent>
          </>
        )}
      </Tabs>
    </aside>
  );
}
