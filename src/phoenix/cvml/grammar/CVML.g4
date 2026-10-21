/*
 * CVML v0.3 -- Candidate Capability Language.
 *
 * Syntax only. Which fields a block accepts, date ordering, evidence rules, etc.
 * live in the semantic analyser (semantic.py), so syntax errors and meaning errors
 * stay separate and each can report precisely.
 */
grammar CVML;

document : header? block* EOF ;

header   : CVML VERSION ';' ;

block    : kind=(PERSON | EDUCATION | EXPERIENCE | PROJECT | SKILLS | AWARD | VIEW)
           title=STRING? '{' member* '}' ;

member   : field | claim ;

field    : name=IDENT ':' value ';' ;

claim    : CLAIM (text=STRING | composed) attr* ';' ;

// structured claim: build(what: "...", using: ["a", "b"], result: "...") -- turned into a sentence deterministically
composed : verb=IDENT '(' slot (',' slot)* ')' ;

slot     : name=IDENT ':' slotvalue ;

slotvalue : STRING                              # SlotString
          | '[' (STRING (',' STRING)*)? ']'     # SlotList
          ;

attr     : status=(CLAIMED | VERIFIED)
         | EVIDENCE '(' STRING (',' STRING)* ')'
         | USES '(' STRING (',' STRING)* ')'
         | TAGGED '(' STRING (',' STRING)* ')'
         ;

value    : STRING            # StringValue
         | DATE              # DateValue
         | PRESENT           # PresentValue
         | '[' (STRING (',' STRING)*)? ']'  # ListValue
         ;

CVML       : 'cvml' ;
PERSON     : 'person' ;
EDUCATION  : 'education' ;
EXPERIENCE : 'experience' ;
PROJECT    : 'project' ;
SKILLS     : 'skills' ;
AWARD      : 'award' ;
VIEW       : 'view' ;
CLAIM      : 'claim' ;
CLAIMED    : 'claimed' ;
VERIFIED   : 'verified' ;
EVIDENCE   : 'evidence' ;
USES       : 'uses' ;
TAGGED     : 'tagged' ;
PRESENT    : 'present' ;

VERSION : [0-9]+ '.' [0-9]+ ;
DATE    : [0-9][0-9][0-9][0-9] ('-' [0-9][0-9])? ;
IDENT   : [a-z] [a-z0-9_]* ;
STRING  : '"' ( '\\' . | ~["\\\r\n] )* '"' ;

LINE_COMMENT  : '//' ~[\r\n]* -> skip ;
BLOCK_COMMENT : '/*' .*? '*/' -> skip ;
WS            : [ \t\r\n]+ -> skip ;
